FROM public.ecr.aws/lambda/python:3.13
COPY backend/requirements.txt /tmp/batchpilot-requirements.txt
RUN pip install --no-cache-dir -r /tmp/batchpilot-requirements.txt --target "${LAMBDA_TASK_ROOT}"
COPY backend/*.py "${LAMBDA_TASK_ROOT}/backend/"
CMD ["backend.aws_entry.api_handler"]
