from datetime import datetime, timezone
import aiohttp

import os
from dotenv import load_dotenv
load_dotenv()

FACEIT_API_TOKEN = os.getenv('FACEIT_API_TOKEN')


def convert_date(date_str):
    try:
        date_obj = datetime.strptime(date_str, "%d/%m/%Y")
        return date_obj.strftime("%Y-%m-%d")
    except ValueError:
        return "Неверный формат даты"

def check_date_range(from_date_str, to_date_str):
    try:
        from_date = datetime.strptime(from_date_str, "%Y-%m-%d")
        to_date = datetime.strptime(to_date_str, "%Y-%m-%d")

        if from_date >= to_date:
            return "Неверный формат даты"

        days_diff = (to_date - from_date).days
        if days_diff > 31:
            return "Неверный формат даты"

        return "Ок"

    except ValueError:
        return "Неверный формат даты"

async def stats(nickname, from_date, to_date):
    flag = True
    from_date = convert_date(from_date)
    to_date = convert_date(to_date)

    if from_date == "Неверный формат даты" or to_date == "Неверный формат даты":
        flag = False
    if flag and check_date_range(from_date, to_date) == "Ок":
        headers = {
            "Authorization": f"Bearer {FACEIT_API_TOKEN}"
        }

        async with aiohttp.ClientSession(headers=headers) as session:
            async with session.get(f"https://open.faceit.com/data/v4/players?nickname={nickname}") as resp:
                if resp.status != 200:
                    raise ValueError("Ошибка при получении player_id")
                data = await resp.json()
                player_id = data.get("player_id")

            ts_from = int(datetime.strptime(from_date, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())
            ts_to = int(datetime.strptime(to_date, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())

            matches = []
            offset = 0
            limit = 20

            while True:
                url = (
                    f"https://open.faceit.com/data/v4/players/{player_id}/history"
                    f"?game=cs2&from={ts_from}&to={ts_to}&offset={offset}&limit={limit}"
                )
                async with session.get(url) as resp:
                    if resp.status != 200:
                        break
                    batch = (await resp.json()).get("items", [])
                    if not batch:
                        break
                    matches.extend(batch)
                    offset += limit

            total_kd = total_adr = total_games = aces = quadro = triples = kills = pistolkills = headshots = 0

            for match in matches:
                match_id = match["match_id"]
                async with session.get(f"https://open.faceit.com/data/v4/matches/{match_id}/stats") as resp:
                    if resp.status != 200:
                        continue
                    stats_data = await resp.json()
                    for team in stats_data["rounds"][0]["teams"]:
                        for player in team["players"]:
                            if player["nickname"].lower() == nickname.lower():
                                total_games += 1
                                total_kd += float(player["player_stats"].get("K/D Ratio", 0))
                                total_adr += float(player["player_stats"].get("ADR", 0))
                                aces += int(player["player_stats"].get("Penta Kills", 0))
                                quadro += int(player["player_stats"].get("Quadro Kills", 0))
                                triples += int(player["player_stats"].get("Triple Kills", 0))
                                kills += int(player["player_stats"].get("Kills", 0))
                                pistolkills += int(player["player_stats"].get("Pistol Kills", 0))
                                headshots += int(player["player_stats"].get("Headshots %", 0))

            if total_games == 0:
                return "не играл"

            kd_avg = round(total_kd / total_games, 2)
            adr_avg = round(total_adr / total_games, 2)
            headshots_avg = round(headshots / total_games, 2)

            return (f"📜 KD: {kd_avg}\n"
                    f"📜 ADR: {adr_avg}\n"
                    f"📜 игры: {total_games}\n"
                    f"5️⃣ эйсы: {aces}\n"
                    f"4️⃣ квадро: {quadro}\n"
                    f"3️⃣ триплы: {triples}\n"
                    f"😵 килы: {kills}\n"
                    f"🔫 килы с пистолета: {pistolkills}\n"
                    f"🎯 % хедшотов: {headshots_avg}")
    else:
        return "ошибка вводных данных"