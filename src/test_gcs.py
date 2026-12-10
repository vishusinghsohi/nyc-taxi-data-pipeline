"""Read-only diagnostic for the configured GCS bucket."""

from google.cloud import storage

if __package__:
    from .ingest_data import Settings
else:
    from ingest_data import Settings


def main():
    config = Settings.from_env()
    bucket = storage.Client(project=config.project).get_bucket(config.bucket, timeout=15)
    print("Bucket:", bucket.name)
    print("Location:", bucket.location)
    print("Storage class:", bucket.storage_class)
    print("Public access prevention:", bucket.iam_configuration.public_access_prevention)


if __name__ == "__main__":
    main()
