import logging

import pytest

from altyazitr.log import get_logger


@pytest.fixture(autouse=True, scope="session")
def no_log_file():
    log = get_logger()
    for handler in list(log.handlers):
        if isinstance(handler, logging.FileHandler):
            log.removeHandler(handler)
            handler.close()
    yield
