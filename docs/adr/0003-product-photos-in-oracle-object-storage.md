# 0003 Product photos live in Oracle Object Storage

Status: accepted, 7 Dec 2026

On a live server, product photos are kept in an Oracle Object Storage bucket, reached through its S3-compatible endpoint with `django-storages` and `boto3`. The bucket is publicly readable, so a photo's address is plain, never expires and can be cached. Uploading and deleting need the secret key, which only the backend holds. A developer's machine keeps photos in `backend/media` as before.

Rejected: a storage volume on the server, which ties photos to one machine and its backups. Amazon S3, which costs about the same to store but charges for every gigabyte sent to customers after the first 100 a month, where Oracle includes 10 TB. Signed, expiring addresses, which suit private files; product photos are not private.

Consequences: nothing in the code names Oracle, so moving to another S3-compatible service is a settings change. Anything private, such as receipts, never goes in this bucket; it gets a private bucket of its own. Answers board question Q1 (SUPE-12).
