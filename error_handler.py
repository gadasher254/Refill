# error_handler.py
import os
import sys
import logging
import traceback
from datetime import datetime
from flask import render_template, request, jsonify


def get_log_dir():
    """Get writable folder for logs"""
    if sys.platform == 'win32':
        base = os.environ.get('LOCALAPPDATA', os.path.expanduser('~'))
    else:
        base = os.path.expanduser('~')
    log_dir = os.path.join(base, 'DrinksDepot', 'logs')
    os.makedirs(log_dir, exist_ok=True)
    return log_dir


def setup_logging(app):
    """Configure app to write errors to a log file"""
    log_dir = get_log_dir()
    log_file = os.path.join(log_dir, f'depot_{datetime.now().strftime("%Y%m")}.log')

    # File handler — logs to file
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(logging.Formatter(
        '%(asctime)s [%(levelname)s] %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    ))

    app.logger.addHandler(file_handler)
    app.logger.setLevel(logging.INFO)
    app.logger.info('=' * 50)
    app.logger.info('Drinks Depot started')
    app.logger.info(f'Log file: {log_file}')
    app.logger.info('=' * 50)


def register_error_handlers(app):
    """Register friendly error pages"""

    @app.errorhandler(404)
    def not_found(e):
        return render_template('error.html',
                               error_code=404,
                               error_title="Page Not Found",
                               error_message="The page you're looking for doesn't exist.",
                               show_home=True), 404

    @app.errorhandler(500)
    def internal_error(e):
        # Log the full error with traceback
        tb = traceback.format_exc()
        app.logger.error(f'Internal Server Error on {request.url}')
        app.logger.error(tb)

        return render_template('error.html',
                               error_code=500,
                               error_title="Something Went Wrong",
                               error_message=("An unexpected error occurred. "
                                              "Your data is safe. Please go back "
                                              "and try again."),
                               error_details=str(e),
                               show_home=True), 500

    @app.errorhandler(Exception)
    def unhandled_exception(e):
        tb = traceback.format_exc()
        app.logger.error(f'Unhandled Exception on {request.url}')
        app.logger.error(tb)

        return render_template('error.html',
                               error_code=500,
                               error_title="Application Error",
                               error_message=("An error occurred while processing "
                                              "your request. Please try again."),
                               error_details=str(e),
                               show_home=True), 500