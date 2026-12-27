import os

# Before anything imports the package: tests never touch the real database.
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://ttc:ttc@localhost:5432/ttc_test"
)
