# SUGGESTED FIX, review only. PrivacyHawk never runs this.
# Writes a fixed copy; swap it in yourself once checked.
from pyspark.sql import SparkSession, functions as F
spark = SparkSession.builder.getOrCreate()
salt = spark.conf.get('privacy.salt', '')  # from your secrets store
df = spark.read.table('kyc_documents')  # or spark.read.format(...).load(path)
df = df.withColumn('aadhaar', F.sha2(F.concat(F.lit(salt), F.col("`aadhaar`").cast("string")), 256))
df.write.mode('overwrite').saveAsTable('kyc_documents_fixed')
