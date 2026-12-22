# SUGGESTED FIX, review only. PrivacyHawk never runs this.
# Writes a fixed copy; swap it in yourself once checked.
from pyspark.sql import SparkSession, functions as F
spark = SparkSession.builder.getOrCreate()
salt = spark.conf.get('privacy.salt', '')  # from your secrets store
df = spark.read.table('intl_customers')  # or spark.read.format(...).load(path)
df = df.withColumn('phone', F.concat(F.lit("XXXXXXXX"), F.expr("right(`phone`, 3)")))
df.write.mode('overwrite').saveAsTable('intl_customers_fixed')
