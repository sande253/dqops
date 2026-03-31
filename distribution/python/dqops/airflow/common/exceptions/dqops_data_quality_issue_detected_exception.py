try:
    from airflow.exceptions import AirflowException
    from airflow.models.taskinstance import TaskInstance
except ImportError:
    AirflowException = Exception
    TaskInstance = object


class DqopsDataQualityIssueDetectedException(AirflowException):
    """
    Exception used in airflow to mark status of task execution as Failed.
    The exception informs that DQOps has detected a data quality issue.
    """

    def __init__(self, ti: object, return_value: dict) -> None:
        error_message: str = "DQOps has detected a data quality issue!"
        super().__init__(error_message)
        if hasattr(ti, "xcom_push"):
            ti.xcom_push("return_value", return_value)
