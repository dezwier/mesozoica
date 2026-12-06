"""The shared lfd-jobs queue table (`lfd_jobs`) and the field id sequences.

Field ensure and survey jobs are rows of this table (see application/field_jobs.py).
"""

from lfd_jobs.queue import jobs_table
from sqlalchemy import Sequence
from sqlmodel import SQLModel

LfdJobs = jobs_table(SQLModel.metadata)
FIELD_JOB_ID_SEQ = Sequence("field_job_id_seq", metadata=SQLModel.metadata)

# Field site and fossil ids (Postgres; SQLite counts in Python). On the metadata so
# create_all makes them too, as the migrations do (1e9 and up, apart from curated ids).
FIELD_SITE_ID_SEQ = Sequence("field_site_id_seq", start=1_000_000_000, metadata=SQLModel.metadata)
FIELD_FOSSIL_ID_SEQ = Sequence("field_fossil_id_seq", start=1_000_000_000, metadata=SQLModel.metadata)
