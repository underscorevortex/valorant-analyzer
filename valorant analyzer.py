import streamlit as st
import requests
import time
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder

st.set_page_config(page_title="Valorant Analyzer", page_icon="🎮", layout="wide")

st.title("🎮 Valorant Performance Analyzer")
st.markdown("Find your best role based on consistency — not just winrate.")

with st.sidebar:
    st.header("Settings")
    api_key = "HDEV-1fe118c7-c4bf-4101-b500-b79ede7c9bc1"
    riot_id = st.text_input("Riot ID (Name#TAG)")
    region = st.selectbox("Region", ["eu", "na", "ap", "kr"])
    game_mode = st.selectbox("Game Mode", ["competitive", "unrated", "all"])
    num_games = st.slider("Number of Games", 10, 50, 20)
    analyze = st.button("Analyze!")

role_map = {
    "Jett": "Duelist", "Reyna": "Duelist", "Phoenix": "Duelist",
    "Neon": "Duelist", "Yoru": "Duelist", "Iso": "Duelist",
    "Skye": "Initiator", "Sova": "Initiator", "Breach": "Initiator",
    "Fade": "Initiator", "Gekko": "Initiator", "KAY/O": "Initiator",
    "Brimstone": "Controller", "Omen": "Controller", "Viper": "Controller",
    "Astra": "Controller", "Harbor": "Controller", "Clove": "Controller",
    "Killjoy": "Sentinel", "Sage": "Sentinel", "Cypher": "Sentinel",
    "Chamber": "Sentinel", "Deadlock": "Sentinel"
}

if analyze:
    if not api_key or not riot_id or "#" not in riot_id:
        st.error("Please fill in all fields correctly!")
    else:
        name = riot_id.split('#')[0]
        tag = riot_id.split('#')[1]
        headers = {"Authorization": api_key}

        with st.spinner("Fetching player data..."):
            account_url = f"https://api.henrikdev.xyz/valorant/v1/account/{name}/{tag}"
            account_data = requests.get(account_url, headers=headers).json()

            if 'data' not in account_data:
                st.error("Player not found! Check your Riot ID and region.")
            else:
                puuid = account_data['data']['puuid']
                st.success(f"Found: {account_data['data']['name']} | Level {account_data['data']['account_level']}")

                matches = []
                start = 0
                progress = st.progress(0)

                while len(matches) < num_games:
                    if game_mode == "all":
                        url = f"https://api.henrikdev.xyz/valorant/v3/matches/{region}/{name}/{tag}?size=10&page={start}"
                    else:
                        url = f"https://api.henrikdev.xyz/valorant/v3/matches/{region}/{name}/{tag}?mode={game_mode}&size=10&page={start}"

                    batch = requests.get(url, headers=headers).json().get('data', [])
                    if not batch:
                        break
                    matches.extend(batch)
                    progress.progress(min(len(matches) / num_games, 1.0))
                    start += 1
                    time.sleep(0.5)

                matches = matches[:num_games]
                st.info(f"Analyzing {len(matches)} games...")

                rows = []
                for match in matches:
                    if not match or not match.get('metadata'):
                        continue
                    map_name = match['metadata']['map']
                    for player in match['players']['all_players']:
                        if player['puuid'] == puuid:
                            agent = player['character']
                            role = role_map.get(agent, "Unknown")
                            kills = player['stats']['kills']
                            deaths = player['stats']['deaths']
                            assists = player['stats']['assists']
                            kd = kills / max(deaths, 1)
                            team = player['team'].lower()
                            won = match.get('teams', {}).get(team, {}).get('has_won', False)
                            rows.append({
                                'agent': agent, 'role': role,
                                'kills': kills, 'deaths': deaths,
                                'assists': assists, 'kd': kd,
                                'map': map_name, 'won': 1 if won else 0
                            })

                df = pd.DataFrame(rows)

                # Overall stats
                st.header("📊 Overall Stats")
                col1, col2, col3, col4 = st.columns(4)
                col1.metric("Total Kills", df['kills'].sum())
                col2.metric("Total Deaths", df['deaths'].sum())
                col3.metric("K/D Ratio", f"{df['kills'].sum() / max(df['deaths'].sum(), 1):.2f}")
                col4.metric("Win Rate", f"{df['won'].mean() * 100:.0f}%")

                # Role stats
                st.header("🎯 Performance by Role")
                role_stats = []
                for role in df['role'].unique():
                    rdf = df[df['role'] == role]
                    loss_df = rdf[rdf['won'] == 0]
                    loss_kd = loss_df['kd'].mean() if len(loss_df) > 0 else 0
                    consistency = (rdf['kd'].mean() * 0.3) + (rdf['kills'].mean() * 0.02) + (loss_kd * 0.3) + (rdf['won'].mean() * 0.3)
                    role_stats.append({
                        'Role': role,
                        'Games': len(rdf),
                        'Avg K/D': round(rdf['kd'].mean(), 2),
                        'Win Rate': f"{rdf['won'].mean()*100:.0f}%",
                        'KD in Losses': round(loss_kd, 2),
                        'Consistency Score': round(consistency, 2)
                    })

                role_df = pd.DataFrame(role_stats).sort_values('Consistency Score', ascending=False)
                st.dataframe(role_df, use_container_width=True)

                best_role = role_df.iloc[0]['Role']
                st.success(f"🏆 Your best role is: **{best_role}**")

                # Agent stats
                st.header("🦸 Performance by Agent")
                agent_stats = []
                for agent in df['agent'].unique():
                    adf = df[df['agent'] == agent]
                    agent_stats.append({
                        'Agent': agent,
                        'Role': role_map.get(agent, 'Unknown'),
                        'Games': len(adf),
                        'Avg K/D': round(adf['kd'].mean(), 2),
                        'Win Rate': f"{adf['won'].mean()*100:.0f}%",
                        'Avg Kills': round(adf['kills'].mean(), 1)
                    })

                st.dataframe(pd.DataFrame(agent_stats).sort_values('Avg K/D', ascending=False), use_container_width=True)

                # Map stats
                st.header("🗺️ Map Win Rates")
                map_stats = []
                for map_name in df['map'].unique():
                    mdf = df[df['map'] == map_name]
                    map_stats.append({
                        'Map': map_name,
                        'Games': len(mdf),
                        'Win Rate': f"{mdf['won'].mean()*100:.0f}%",
                        'Avg K/D': round(mdf['kd'].mean(), 2)
                    })

                st.dataframe(pd.DataFrame(map_stats).sort_values('Win Rate', ascending=False), use_container_width=True)
                # ML Prediction
                st.header("🤖 ML Role Prediction")

                if len(df) > 5:
                    le_agent = LabelEncoder()
                    le_role = LabelEncoder()
                    le_map = LabelEncoder()

                    df['agent_enc'] = le_agent.fit_transform(df['agent'])
                    df['role_enc'] = le_role.fit_transform(df['role'])
                    df['map_enc'] = le_map.fit_transform(df['map'])

                    X = df[['agent_enc', 'role_enc', 'kills', 'deaths', 'assists', 'kd', 'map_enc']]
                    y = df['won']

                    model = RandomForestClassifier(n_estimators=100, random_state=42)
                    model.fit(X, y)

                    roles = df['role'].unique()
                    predictions = {}

                    for role in roles:
                        role_df = df[df['role'] == role]
                        avg_kills = role_df['kills'].mean()
                        avg_deaths = role_df['deaths'].mean()
                        avg_assists = role_df['assists'].mean()
                        avg_kd = role_df['kd'].mean()
                        best_map = role_df.groupby('map')['won'].mean().idxmax()
                        loss_df = role_df[role_df['won'] == 0]
                        loss_kd = loss_df['kd'].mean() if len(loss_df) > 0 else avg_kd

                        sample = [[
                            le_agent.transform([role_df['agent'].mode()[0]])[0],
                            le_role.transform([role])[0],
                            avg_kills, avg_deaths, avg_assists, avg_kd,
                            le_map.transform([best_map])[0]
                        ]]

                        win_prob = model.predict_proba(sample)[0][1]
                        consistency = (avg_kd * 0.3) + (avg_kills * 0.02) + (loss_kd * 0.3) + (
                                    role_df['won'].mean() * 0.3)
                        predictions[role] = {'win_prob': win_prob, 'consistency': consistency}

                    best_role = max(predictions, key=lambda x: predictions[x]['win_prob'])

                    st.markdown("### Predicted Win Probability by Role")
                    for role, p in sorted(predictions.items(), key=lambda x: x[1]['win_prob'], reverse=True):
                        st.progress(p['win_prob'])
                        st.write(
                            f"**{role}**: {p['win_prob'] * 100:.0f}% win probability | Consistency: {p['consistency']:.2f}")

                    st.success(f"🏆 ML Model predicts your best role is: **{best_role}**")
                else:
                    st.warning("Need more games for ML prediction — try increasing game count!")
