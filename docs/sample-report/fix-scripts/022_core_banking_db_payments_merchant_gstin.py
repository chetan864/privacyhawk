# SUGGESTED FIX, review only. PrivacyHawk never runs this.
# Writes a fixed copy; swap it in yourself once checked.
from pyspark.sql import SparkSession, functions as F
spark = SparkSession.builder.getOrCreate()
salt = spark.conf.get('privacy.salt', '')  # from your secrets store
df = spark.read.table('payments')  # or spark.read.format(...).load(path)
df = df.withColumn('merchant_gstin', F.concat(F.lit("XXXXXXXX"), F.expr("right(`merchant_gstin`, 4)")))
df.write.mode('overwrite').saveAsTable('payments_fixed')
