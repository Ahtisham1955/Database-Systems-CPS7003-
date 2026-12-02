"""Install measured indexes without replacing existing records."""
import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.database import DEFAULT_DATABASE
from app.repositories.maintenance import install_indexes
from app.repositories.records import DatabaseOperationError

if __name__=='__main__':
    parser=argparse.ArgumentParser(description='Install the measured appointment indexes and refresh planner statistics.')
    parser.add_argument('--database',type=Path,default=DEFAULT_DATABASE)
    args=parser.parse_args()
    try:
        count=install_indexes(args.database)
    except (ValueError,DatabaseOperationError) as error:
        parser.exit(1,f'Optimisation failed: {error}\n')
    print(f'Installed {count} indexes; appointment planner statistics refreshed. Existing records preserved.')
