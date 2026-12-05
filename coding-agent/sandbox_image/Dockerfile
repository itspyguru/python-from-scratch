# The sandbox the agent's tests run in: no network, no secrets, only the project folder mounted.
FROM python:3.12-slim
RUN pip install --no-cache-dir pytest==9.1.0
RUN useradd -m runner
USER runner
WORKDIR /work
