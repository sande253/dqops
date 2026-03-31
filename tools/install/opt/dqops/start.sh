#!/bin/bash
# DQOps Python Docker Start Script
# This script starts DQOps as a Docker container

# Change the version if a specific version is desired
docker_image_version=latest

# Set the API Key (optional)
dqo_cloud_api_key=

# Set the URL
dqo_ui_url=http://`hostname`

# Pull the Python Docker image
docker pull dqops/dqo-python:$docker_image_version

if [ $? -ne 0 ]; then
  echo "Cannot download the docker image, version $docker_image_version, using the latest version"
  docker_image_version=latest
  docker pull dqops/dqo-python:$docker_image_version
fi

docker run \
       --name dqops \
       --rm \
       -p 80:8888 \
       -v /opt/dqops/userhome:/app/userhome \
       --network=host \
       -e DQOPS_USERHOME=/app/userhome \
       -e DQOPS_HOST=0.0.0.0 \
       -e DQOPS_PORT=8888 \
       -e DQOPS_API_KEY=$dqo_cloud_api_key \
       dqops/dqo-python:$docker_image_version
