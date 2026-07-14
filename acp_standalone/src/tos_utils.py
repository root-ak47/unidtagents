from minio import Minio
import os
import urllib.request
import json

class TosClient:
    ak = ""
    sk = ""
    endpoint_dev = "tos-s3-cn-guangzhou.volces.com"
    endpoint_production = "tos-cn-guangzhou.ivolces.com"
    bucket_name = "airepo"
    object_key = "rag/chunking/"
    region = "cn-guangzhou"

    def __init__(self):
        self.client = Minio(endpoint=TosClient.endpoint_dev,
                            region=TosClient.region,
                            access_key=TosClient.ak,
                            secret_key=TosClient.sk,
                            )

        self.client.enable_virtual_style_endpoint()

        # Create bucket if not exist.
        found = self.client.bucket_exists(TosClient.bucket_name)
        if not found:
            self.client.make_bucket(TosClient.bucket_name)
            print(f"TOS--Created bucket: {TosClient.bucket_name}")
        else:
            print(f"TOS--Bucket {self.bucket_name} already exists")

    def upload_file(self, filename, target_dir):
        object_key = f"{TosClient.object_key}{target_dir}{os.path.basename(filename)}"
        try:
            self.client.fput_object(
                self.bucket_name, object_key, filename, metadata={"x-amz-acl": "public-read"}
            )
            print(f"TOS--Successfully upload file {filename} to {object_key}")
            url = f"https://{TosClient.bucket_name}.{TosClient.endpoint_dev}/{object_key}"
            return url
        except Exception as e:
            print(f"TOS--Upload file {filename} failed\n{e}")

    @staticmethod
    def read_llama_docs(uuid):
        url = f"https://{TosClient.bucket_name}.{TosClient.endpoint_dev}/{TosClient.object_key}{uuid}/{uuid}.json"
        with urllib.request.urlopen(url) as response:
            try:
                data = json.loads(response.read())
            except Exception as e:
                raise e

        return data

    @staticmethod
    def download_md(uuid, mode):
        url = f"https://{TosClient.bucket_name}.{TosClient.endpoint_dev}/{TosClient.object_key}{uuid}_{mode}/{uuid}.md"
        with urllib.request.urlopen(url) as response:
            data = response.read()

        return data
