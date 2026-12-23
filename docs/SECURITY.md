# Security

This is a local library for trusted file paths. It has no authentication or remote interface. The caller controls source and output locations, including the use of symbolic links. It does not provide directory confinement.

Do not use it as a public upload service. Native parsers can have defects; bounds on input bytes, image pixels and output pixels do not guarantee a time or memory bound on every malformed file. For untrusted documents, use separate processes with time, memory, filesystem and network limits. ForgeBridge uses an offline read-only checkout.

Do not expand archive members during detection. The ZIP directory entry limit applies after the standard library parses the directory. No content is extracted. Do not execute document scripts or macros. The application does not obtain passwords, write to the source or log document content.
