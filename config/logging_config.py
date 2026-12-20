#central logging setup for entire project
# 
import logging 
import sys


def setup_logging(name:str)-> logging.Logger:
    '''
    this function is called at the top of every py file
    each file will get its own logger, namespaced to that file path
    this means log lines will show,which file generated them 
    '''

    logger=logging.getLogger(name)
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    #
    handler=logging.StreamHandler(sys.stdout)
    formatter=logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(formatter)

    logger.addHandler(handler)
    logger.propagate=False
    return logger