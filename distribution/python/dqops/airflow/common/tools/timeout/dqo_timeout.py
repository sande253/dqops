import logging
from typing import Optional

try:
    from airflow.exceptions import AirflowException
    from airflow.models.taskinstance import TaskInstance
except ImportError:
    AirflowException = Exception
    TaskInstance = object


def handle_dqo_timeout(
    fail_on_timeout: bool,
    ti: Optional[object] = None,
    return_value: Optional[dict] = None,
) -> None:
    """
    Method handles timeout from dqo api.

    Parameters
    ----------
    fail_on_timeout : bool
        When set to True it causes that airflow task is marked as Failed
        by throwing an AirflowException.
    ti : TaskInstance, optional
        The Airflow task instance used to push the return value via XCom.
    return_value : dict, optional
        The job result dictionary to push to XCom on failure.
    """
    timeout_message: str = "DQOps' job has timed out!"

    if fail_on_timeout:
        logging.error(timeout_message)
        if ti is not None and return_value is not None:
            ti.xcom_push("return_value", return_value)
        raise AirflowException(timeout_message)
    else:
        logging.warning(timeout_message)
