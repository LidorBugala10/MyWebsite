import sqlite3

def update_images():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    
    updates = [
        ('/static/images/champions_league.png', 'Champions League: Real Madrid vs Man City'),
        ('/static/images/premier_league.png', 'Premier League: Arsenal vs Liverpool'),
        ('/static/images/el_clasico.png', 'La Liga: El Clásico - Barcelona vs Real Madrid'),
        ('/static/images/nba_finals.png', 'NBA Finals: Lakers vs Celtics'),
        ('/static/images/euroleague.png', 'EuroLeague: Olympiacos vs Panathinaikos'),
        ('/static/images/nba_warriors.png', 'NBA: Warriors vs Suns')
    ]
    
    for img, title in updates:
        cursor.execute("UPDATE tickets SET image_url = ? WHERE title = ?", (img, title))
        
    conn.commit()
    conn.close()
    print("Database ticket image URLs updated successfully.")

if __name__ == "__main__":
    update_images()
