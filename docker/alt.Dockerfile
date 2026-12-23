# A different userland for the transfer experiment: another distribution, C library and Python patch release.
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends strace fontconfig fonts-dejavu-core libgomp1 libgl1 \
      libglib2.0-0t64 util-linux && rm -rf /var/lib/apt/lists/* && ln -s /usr/local/bin/python3.12 /usr/bin/python3.12 && ln -sf python3.12 /usr/bin/python3
