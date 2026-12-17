# Build from backend/:  docker build -f media/Dockerfile -t andaaz-media .
FROM mwader/static-ffmpeg:7.1 AS ffmpeg

FROM public.ecr.aws/lambda/python:3.12
COPY --from=ffmpeg /ffmpeg /ffprobe /usr/local/bin/
COPY andaaz ${LAMBDA_TASK_ROOT}/andaaz
COPY media ${LAMBDA_TASK_ROOT}/media
CMD ["media.app.prepare"]
