# Build from backend/:  docker build -f media/Dockerfile -t andaaz-media .
FROM mwader/static-ffmpeg:7.1 AS ffmpeg

FROM public.ecr.aws/lambda/python:3.12
COPY --from=ffmpeg /ffmpeg /ffprobe /usr/local/bin/
COPY media/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
# Weights are baked in: Lambda's filesystem is read-only outside /tmp.
ENV HF_HOME=/opt/hf
RUN python -c "from faster_whisper import download_model; download_model('large-v3-turbo')" && chmod -R a+rX /opt/hf
COPY andaaz ${LAMBDA_TASK_ROOT}/andaaz
COPY media ${LAMBDA_TASK_ROOT}/media
COPY handlers ${LAMBDA_TASK_ROOT}/handlers
CMD ["handlers.pipeline.prepare"]
