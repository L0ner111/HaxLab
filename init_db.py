from pathlib import Path
import os
from src.database.store import connect
from src.adapters.local import read, install


def initialize(path=None):
    if not path:
        folder = Path(os.environ.get('LOCALAPPDATA',Path.home()))/'HexLab'
        folder.mkdir(exist_ok=True)
        path = folder/'hexlab.db'
    db = connect(path)
    if not db.execute('SELECT 1 FROM data_versions').fetchone():
        install(db,read(Path(__file__).parent/'data/demo.csv'),True)
    return db


if __name__=='__main__':
    print(initialize().execute('pragma database_list').fetchone()[2])
