# Deployment note

Phase 1 is a Python library. It has no service, port, database, ingress or UDA registration. Install it in an isolated environment after acceptance and licence approval. To revert an installation, restore the previous approved package and dependency versions. No data migration is necessary.

A future service needs a separate UDA manifest, health check, prefix acceptance, resource controls, backup and security review. Do not deploy this candidate.
