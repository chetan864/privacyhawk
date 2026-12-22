# SUGGESTED FIX, review only. PrivacyHawk never runs this.
# Writes a fixed copy; swap it in yourself once checked.
from pyspark.sql import SparkSession, functions as F
spark = SparkSession.builder.getOrCreate()
salt = spark.conf.get('privacy.salt', '')  # from your secrets store
df = spark.read.table('dim_customer')  # or spark.read.format(...).load(path)
df = df.withColumn('mobile', F.concat(F.lit("XXXXXXXX"), F.expr("right(`mobile`, 3)")))
df.write.mode('overwrite').saveAsTable('dim_customer_fixed')
