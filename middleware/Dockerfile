# Use an official Python runtime as a parent image
FROM python:3.9-slim

# Set the working directory in the container
WORKDIR /app

# Copy the Python script into the container
COPY openevse_middleware.py .

# Install the required Python package
RUN pip install --no-cache-dir paho-mqtt==2.1.0

# Command to run the Python script
CMD ["python3", "openevse_middleware.py"]
