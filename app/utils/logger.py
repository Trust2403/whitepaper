import logging
import os

def get_logger(name="whitepaper_backend"):
    """
    Returns a configured logger instance.
    Logs to console and optionally to a file if LOG_TO_FILE is enabled.
    """
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)  # You can set this dynamically if needed

    # Avoid adding multiple handlers during reloads
    if logger.hasHandlers():
        return logger

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.DEBUG)

    formatter = logging.Formatter(
        "[%(asctime)s] %(levelname)s in %(module)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # Optional: File logging
    if os.getenv("LOG_TO_FILE", "False").lower() == "true":
        log_dir = os.getenv("LOG_DIR", "logs")
        os.makedirs(log_dir, exist_ok=True)
        file_handler = logging.FileHandler(os.path.join(log_dir, "app.log"))
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger
