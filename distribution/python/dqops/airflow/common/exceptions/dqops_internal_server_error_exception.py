try:
    from airflow.exceptions import AirflowException
except ImportError:
    AirflowException = Exception


class DqopsInternalServerErrorException(AirflowException):
    """
    Exception used in airflow to mark status of task execution as Failed.
    The exception is thrown on internal server error from DQOps server API.
    """

    def __init__(self) -> None:
        error_message: str = "DQOps server responded with Internal Server Error!"
        super().__init__(error_message)
