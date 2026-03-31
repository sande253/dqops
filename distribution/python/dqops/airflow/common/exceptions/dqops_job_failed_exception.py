try:
    from airflow.exceptions import AirflowException
    from airflow.models.taskinstance import TaskInstance
except ImportError:
    AirflowException = Exception
    TaskInstance = object


class DqopsJobFailedException(AirflowException):
    """
    Exception used in airflow to mark status of task execution as Failed.
    The exception informs that a DQOps' job has failed.
    """

    def __init__(self, ti: object, return_value: dict) -> None:
        error_message: str = "DQOps job has failed!"
        super().__init__(error_message)
        if hasattr(ti, "xcom_push"):
            ti.xcom_push("return_value", return_value)
