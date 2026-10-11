# Third-party notices

This project adapts parts of [daimiaopeng/coolapk-desktop](https://github.com/daimiaopeng/coolapk-desktop), pinned at commit `a2607fe7134a1b32e10e4ca0f597000faca7bb40`.

Copyright (c) 2026 daimiaopeng. Licensed under the MIT License. The original license is reproduced in [assets/LICENSE.upstream](assets/LICENSE.upstream).

Upstream-derived components include:

- `scripts/auth.py`: a Python port of the Token V3 signing algorithm in `src-tauri/src/coolapk/auth.rs`.
- `assets/auth_blob.b64`: the upstream embedded authentication data, copied unchanged.
- `scripts/catalog.py`, `scripts/coolapk.py` and API references: request contracts and image upload/publishing behavior based on `src-tauri/src/coolapk/client.rs`.

Python dependencies (`bcrypt`, `requests`, `PySocks`, `Pillow` and their dependencies) are installed separately; their source or binary distributions are not vendored into this repository. Each remains subject to its own license.

CoolAPK trademarks and service-provided content are not licensed by this repository.
