# ruff: noqa: EXE002  (the NTFS mount reports every file as executable)
"""A fixed eval set for comparing agent architectures on the same turns.

``samples`` builds 100 read-only turns from a tenant's real data, ``grader``
scores one run, ``runner`` executes both arms and reports per category.
"""
