
# logger_setup.py
import logging
import os
from logging.handlers import RotatingFileHandler

def setup_logging(log_dir: str = 'logs') -> logging.Logger:
    os.makedirs(log_dir, exist_ok=True)
    logger = logging.getLogger('ping_monitor')
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = RotatingFileHandler(
            os.path.join(log_dir, 'monitor.log'),
            maxBytes=1_000_000,
            backupCount=3,
            encoding='utf-8'
        )
        fmt = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        handler.setFormatter(fmt)
        logger.addHandler(handler)
        console = logging.StreamHandler()
        console.setFormatter(fmt)
        logger.addHandler(console)
    return logger
