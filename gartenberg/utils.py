from storages.backends.s3boto import S3BotoStorage

def MediaS3BotoStorage():
    return S3BotoStorage(location='media')
