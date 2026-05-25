from app import create_app, db, socketio # type: ignore

app = create_app()

if __name__ == '__main__':
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == 'init-db':
        with app.app_context():
            db.create_all()
            print("Database initialized.")
    else:
        socketio.run(app, debug=True)
