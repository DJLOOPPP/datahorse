import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.apache.spark.sql.*;
import org.apache.spark.sql.types.*;
import static org.apache.spark.sql.functions.*;

public class OlistBuild {
  static SparkSession spark;
  static String out;
  static void publish(String name, Dataset<Row> data) {
    String path = out+"/"+name;
    boolean fact = name.startsWith("dwd_");
    String key = fact ? "order_month" : "batch_id";
    if (!fact) data=data.withColumn(key,lit(out.substring(out.lastIndexOf('/')+1)));
    data.coalesce(1).write().mode("errorifexists").partitionBy(key).parquet(path);
    Dataset<Row> stored=spark.read().parquet(path);
    stored.createOrReplaceTempView(name);
    List<Row> parts=stored.groupBy(key).count().orderBy(key).collectAsList();
    long count=0;
    StringBuilder alter=new StringBuilder("ALTER TABLE "+name+" ADD IF NOT EXISTS");
    for(Row p:parts) {
      if(p.isNullAt(0)) throw new IllegalStateException("Missing partition "+name);
      count+=p.getLong(1);
      alter.append(" PARTITION ("+key+"='"+p.getString(0)+"')");
    }
    List<String> fields=new ArrayList<>();
    for(StructField f:stored.schema().fields()) if(!key.equals(f.name()))
      fields.add("`"+f.name()+"` "+f.dataType().catalogString());
    System.out.println("TABLE|"+name+"|"+count+"|"+parts.size());
    System.out.println("DDL|CREATE EXTERNAL TABLE "+name+" ("+String.join(",",fields)+") PARTITIONED BY ("+key+" string) STORED AS PARQUET LOCATION '"+path+"';");
    System.out.println("DDL|"+alter.toString()+";");
  }
  static String read(String path) throws Exception {
    return new String(Files.readAllBytes(Paths.get(path)), StandardCharsets.UTF_8);
  }
  public static void main(String[] args) throws Exception {
    spark=SparkSession.builder().appName("Olist-04-Warehouse")
      .config("spark.sql.shuffle.partitions","4").config("spark.sql.sources.partitionColumnTypeInference.enabled","false")
      .config("spark.sql.parquet.writeLegacyFormat","true")
      .config("spark.sql.session.timeZone","Asia/Shanghai")
      .config("spark.sql.ansi.enabled","false").getOrCreate();
    spark.sparkContext().setLogLevel("WARN");
    System.out.println("APPLICATION|"+spark.sparkContext().applicationId()+"|"+spark.sparkContext().master());
    out=args[1];
    for(String line:read("sources.tsv").split("\\r?\\n")){
      String[] a=line.split("\\t");
      String[] names=a[1].split(",");
      StructType schema=new StructType();
      for(String n:names) schema=schema.add(n,DataTypes.StringType,true);
      spark.read().option("sep","\t").option("quote","").option("mode","FAILFAST")
          .option("nullValue","__NULL__").schema(schema).csv(args[0]+"/"+a[0]).createOrReplaceTempView("raw_"+a[0]);
    }
    for(String statement:read("build.sql").split(";")){
      String s=statement.trim();
      if(s.isEmpty()) continue;
      String[] parts=s.split("\\s+",5);
      if(parts.length!=5 || !parts[0].equals("CREATE") || !parts[3].equals("AS")) throw new IllegalStateException(s);
      publish(parts[2],spark.sql(parts[4]));
    }
    for(String statement:read("audit.sql").split(";")){
      if(statement.trim().isEmpty()) continue;
      for(Row r:spark.sql(statement.trim()).collectAsList()){
        List<String> cols=new ArrayList<>();
        for(int i=0;i<r.size();i++) cols.add(r.isNullAt(i) ? "NULL" : r.get(i).toString());
        System.out.println("TEST|"+String.join("|",cols));
      }
    }
    spark.stop();
    System.out.println("COMPLETED|"+out);
  }
}

