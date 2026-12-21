"""Run the read-only DBMS lab examples against the local demo database."""
import sqlite3
import app


def main():
    app.initialize()
    script = (app.ROOT / 'db' / 'queries.sql').read_text(encoding='utf-8')
    with app.connect() as db:
        statement = ''
        for line in script.splitlines(keepends=True):
            statement += line
            if sqlite3.complete_statement(statement):
                cursor = db.execute(statement)
                print('\n' + statement.strip().splitlines()[0])
                print(' | '.join(column[0] for column in cursor.description))
                for row in cursor:
                    print(' | '.join(str(value) for value in row))
                statement = ''


if __name__ == '__main__':
    main()
