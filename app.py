import streamlit as st
import nsepython
import mibian
import pandas as pd
from datetime import datetime
import time

st.set_page_config(page_title="Nifty Deep ITM Delta Tables", layout="wide")
st.title("🛡️ Nifty Deep ITM Delta Monitor")
st.markdown("Live NSE Data | Auto-Refresh: 30s | Expiries: This Week, Next, Monthly")

# Expiries (Dec 2025 example – update dates as needed)
expiries = {
    "This Week (11-Dec-2025)": "11-Dec-2025",
    "Next Week (18-Dec-2025)": "18-Dec-2025",
    "Monthly (25-Dec-2025)": "25-Dec-2025"
}
days_left = {"This Week (11-Dec-2025)": 4, "Next Week (18-Dec-2025)": 11, "Monthly (25-Dec-2025)": 18}

@st.cache_data(ttl=30)
def fetch_data():
    # Nifty Futures (approx via index; for exact futures, adjust)
    nifty_quote = nsepython.nse_quote("NIFTY 50")
    spot = nifty_quote['lastPrice']
    prev_close = nifty_quote['previousClose']
    diff = spot - prev_close
    
    tables = {}
    for name, exp_date in expiries.items():
        try:
            chain = nsepython.nse_optionchain_symbol("NIFTY", exp_date)
            df = pd.DataFrame(chain['records']['data'])
            
            def calc_delta(row, opt_type):
                iv = row['CE']['impliedVolatility'] / 100 if opt_type == 'CE' else row['PE']['impliedVolatility'] / 100
                T = days_left[name] / 365
                if opt_type == 'CE':
                    return mibian.BS([spot, row['strikePrice'], iv * spot, T], volatility_type=mibian.CALL).delta
                else:
                    return mibian.BS([spot, row['strikePrice'], iv * spot, T], volatility_type=mibian.PUT).delta
            
            df['delta_CE'] = df.apply(lambda row: calc_delta(row, 'CE'), axis=1)
            df['delta_PE'] = df.apply(lambda row: calc_delta(row, 'PE'), axis=1)
            
            # Filter Top 3 CE (>0.9) & PE (<-0.9)
            ce_df = df[df['delta_CE'] > 0.9].nlargest(3, 'delta_CE')[['strikePrice', 'delta_CE']].copy()
            pe_df = df[df['delta_PE'] < -0.9].nsmallest(3, 'delta_PE')[['strikePrice', 'delta_PE']].copy()
            ce_df['Type'] = 'CE'; pe_df['Type'] = 'PE'
            ce_df['Delta_x_Change'] = ce_df['delta_CE'] * diff
            pe_df['Delta_x_Change'] = pe_df['delta_PE'] * diff
            ce_df['T_NT'] = ce_df['Delta_x_Change'].apply(lambda x: 'T' if abs(x) > abs(diff) else 'NT')
            pe_df['T_NT'] = pe_df['Delta_x_Change'].apply(lambda x: 'T' if abs(x) > abs(diff) else 'NT')
            table_df = pd.concat([ce_df, pe_df])
            table_df['Delta'] = table_df['delta_CE'].fillna(table_df['delta_PE'])
            table_df = table_df[['strikePrice', 'Type', 'Delta', 'Delta_x_Change', 'T_NT']].round(3)
            
            tables[name] = {'spot': spot, 'diff': diff, 'table': table_df}
        except:
            tables[name] = {'spot': spot, 'diff': diff, 'table': pd.DataFrame()}  # Fallback
    
    return tables

data = fetch_data()
col1, col2 = st.columns(2)
with col1:
    st.metric("Nifty Futures Price", f"{data['This Week (11-Dec-2025)']['spot']:.2f}")
with col2:
    st.metric("Price Diff", f"{data['This Week (11-Dec-2025)']['diff']:.2f}")

for name, d in data.items():
    st.subheader(f"**{name}**")
    st.dataframe(d['table'], use_container_width=True, hide_index=True)

time.sleep(30)
st.rerun()
