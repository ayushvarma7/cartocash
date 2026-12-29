FROM apache/airflow:3.4.1-python3.12
# dbt and the loaders live in their own virtual environment so their pins cannot clash with Airflow.
USER root
RUN python -m venv /opt/dbt-venv && chown -R airflow:0 /opt/dbt-venv
USER airflow
COPY requirements.txt /tmp/dbt-requirements.txt
RUN /opt/dbt-venv/bin/python -m pip install --no-cache-dir -r /tmp/dbt-requirements.txt
