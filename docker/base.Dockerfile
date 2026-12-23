# Operating-system base image of the takeover experiments: distribution Python, tracer, no research software.
FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends python3.12 python3.12-venv libpython3.12 strace \
      fontconfig fonts-dejavu-core libgomp1 libgl1 libglib2.0-0t64 util-linux locales && rm -rf /var/lib/apt/lists/* && ln -sf python3.12 /usr/bin/python3
