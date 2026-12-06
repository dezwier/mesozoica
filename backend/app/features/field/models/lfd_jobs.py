"""The shared lfd-jobs queue table (`lfd_jobs`) and the field job id sequence.

Field ensure and survey jobs are rows of this table (see application/field_jobs.py).
"""

from lfd_jobs.queue import jobs_table
from sqlalchemy import Sequence
from sqlmodel import SQLModel

LfdJobs = jobs_table(SQLModel.metadata)
FIELD_JOB_ID_SEQ = Sequence("field_job_id_seq", metadata=SQLModel.metadata)
