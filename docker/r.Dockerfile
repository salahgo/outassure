# R base image of the second corpus: R 4.4.1, compilers, tracer and the system libraries common R packages link to.
FROM rocker/r-ver:4.4.1
RUN apt-get update && apt-get install -y --no-install-recommends strace libcurl4-openssl-dev libssl-dev libxml2-dev libgsl-dev \
      libfontconfig1-dev libfreetype6-dev libpng-dev libtiff5-dev libjpeg-dev libharfbuzz-dev libfribidi-dev libcairo2-dev \
      libgmp-dev libmpfr-dev libglpk-dev libudunits2-dev libgdal-dev libgeos-dev libproj-dev libsodium-dev libnode-dev jags \
      libmagick++-dev libfftw3-dev libhdf5-dev libnetcdf-dev libglu1-mesa-dev libgl1-mesa-dev libx11-dev xvfb cmake pandoc zlib1g-dev \
      libuv1-dev libzmq3-dev libpoppler-cpp-dev libgit2-dev libssh2-1-dev libnlopt-dev && rm -rf /var/lib/apt/lists/*
