try:
    from sqlmodel import col
    print("sqlmodel.col: OK")
except ImportError as e:
    print(f"sqlmodel.col: FAIL - {e}")

try:
    from sqlalchemy import literal_column
    print("sqlalchemy.literal_column: OK")
except ImportError as e:
    print(f"sqlalchemy.literal_column: FAIL - {e}")

try:
    from sqlalchemy import Column
    print("sqlalchemy.Column: OK")
except ImportError as e:
    print(f"sqlalchemy.Column: FAIL - {e}")

try:
    import sqlalchemy
    # In SA 2.x col is accessible via sa.orm
    from sqlalchemy.orm import mapped_column
    print("sqlalchemy.orm.mapped_column: OK")
except ImportError as e:
    print(f"sqlalchemy.orm.mapped_column: FAIL - {e}")

try:
    from sqlalchemy.sql import column as sa_column
    print("sqlalchemy.sql.column: OK")
except ImportError as e:
    print(f"sqlalchemy.sql.column: FAIL - {e}")

