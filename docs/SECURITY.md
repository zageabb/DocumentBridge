# Security

This is a local library for trusted file paths. It has no authentication or remote interface. The caller controls source and output locations, including the use of symbolic links. It does not provide directory confinement.

Do not use it as a public upload service. Native parsers can have defects; bounds on input bytes, image pixels and output pixels do not guarantee a time or memory bound on every malformed file. For untrusted documents, use separate processes with time, memory, filesystem and network limits. ForgeBridge uses an offline read-only checkout.

Do not expand archive members during detection. The ZIP directory entry limit applies after the standard library parses the directory. No content is extracted. Do not execute document scripts or macros. The application does not obtain passwords, write to the source or log document content.

Office packages have a 4096-entry limit, a 48 MiB total declared expanded-size limit and a 16 MiB limit for each member. The preflight rejects duplicate or unsafe member paths, encrypted members, and DTD or entity declarations in XML and relationship files. It reads XML members in memory; it does not extract them to disk. These checks are not a complete Office package validator. Use the process limits specified above. The Excel parser disables external links and uses saved values. The preview functions do not resolve external pictures or execute embedded content.

The text adapter examines only the first 128 KiB after the core input-size check. HTML attributes, user CSS, script, embedded frames and other active content do not control rendering. The adapter performs no resource fetch. Markdown link targets are not opened. XML, YAML and source files are literal text, not executable input. CSV formulas remain literal. JSON formatting is limited to small documents. The prefix limit is not full-file validation. Continue to use process-level resource limits for untrusted files.
