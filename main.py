
# main.py
from config import ConfigManager
from logger_setup import setup_logging
from ui_tk import App

def main():
    cfgm = ConfigManager('config.json')
    cfgm.load()
    logger = setup_logging('logs')
    app = App(cfgm, logger)
    app.mainloop()

if __name__ == '__main__':
    main()
