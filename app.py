import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta

st.set_page_config(page_title="국내 주식 대시보드", page_icon="📈", layout="wide")

st.markdown("""
<style>
[data-testid="metric-container"] {
    background: #1a1a2e;
    border: 1px solid #16213e;
    border-radius: 10px;
    padding: 15px 20px;
}
</style>
""", unsafe_allow_html=True)

STOCKS = {
    "삼성전자":       "005930.KS",
    "SK하이닉스":     "000660.KS",
    "LG에너지솔루션": "373220.KS",
    "삼성바이오로직스":"207940.KS",
    "현대차":         "005380.KS",
    "기아":           "000270.KS",
    "셀트리온":       "068270.KS",
    "POSCO홀딩스":    "005490.KS",
    "NAVER":          "035420.KS",
    "카카오":         "035720.KS",
}

PLOT_BG = "rgba(0,0,0,0)"
GRID_COLOR = "rgba(128,128,128,0.15)"
MA_COLORS = {5: "#f59e0b", 20: "#8b5cf6", 60: "#ec4899", 120: "#06b6d4"}


@st.cache_data(ttl=300)
def load_data(ticker: str, start, end) -> pd.DataFrame:
    return yf.Ticker(ticker).history(start=str(start), end=str(end))


@st.cache_data(ttl=300)
def load_all(start, end) -> dict:
    result = {}
    for name, ticker in STOCKS.items():
        df = load_data(ticker, start, end)
        if not df.empty:
            result[name] = df
    return result


def base_layout(height=500):
    return dict(
        height=height,
        plot_bgcolor=PLOT_BG,
        paper_bgcolor=PLOT_BG,
        xaxis=dict(showgrid=True, gridcolor=GRID_COLOR),
        yaxis=dict(showgrid=True, gridcolor=GRID_COLOR),
    )


# ── 사이드바 ──────────────────────────────────────────────
st.sidebar.title("⚙️ 설정")
mode = st.sidebar.radio("보기 모드", ["전체 현황", "개별 종목 분석", "종목 비교"])

PERIODS = {"1개월": 30, "3개월": 90, "6개월": 180, "1년": 365, "2년": 730}
sel_period = st.sidebar.selectbox("기간", list(PERIODS.keys()), index=3)
end_date = datetime.today()
start_date = end_date - timedelta(days=PERIODS[sel_period])

start = st.sidebar.date_input("시작일", start_date)
end   = st.sidebar.date_input("종료일", end_date)

if start >= end:
    st.sidebar.error("시작일이 종료일보다 늦을 수 없습니다.")
    st.stop()

# ── 전체 현황 ─────────────────────────────────────────────
if mode == "전체 현황":
    st.title("📈 국내 주식 10종목 전체 현황")

    with st.spinner("데이터 수집 중..."):
        all_data = load_all(start, end)

    # 종목 카드
    cols = st.columns(5)
    for i, (name, df) in enumerate(all_data.items()):
        latest = df["Close"].iloc[-1]
        prev   = df["Close"].iloc[-2] if len(df) > 1 else latest
        pct    = (latest - prev) / prev * 100
        cols[i % 5].metric(name, f"{int(latest):,}원", f"{pct:+.2f}%")

    st.divider()

    # 기간 수익률 바 차트
    st.subheader(f"📊 기간 수익률 비교 ({sel_period})")
    returns = {
        name: (df["Close"].iloc[-1] / df["Close"].iloc[0] - 1) * 100
        for name, df in all_data.items() if len(df) > 1
    }
    ret_df = pd.Series(returns).sort_values()
    colors = ["#ef4444" if v < 0 else "#22c55e" for v in ret_df]

    fig = go.Figure(go.Bar(
        x=ret_df.values,
        y=ret_df.index,
        orientation="h",
        marker_color=colors,
        text=[f"{v:+.2f}%" for v in ret_df],
        textposition="outside",
    ))
    fig.update_layout(**base_layout(400), xaxis_title="수익률 (%)", showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

    st.divider()

    # 종가 추이 멀티라인
    st.subheader("📉 전체 종목 종가 추이 (정규화, 시작=100)")
    fig2 = go.Figure()
    for name, df in all_data.items():
        norm = df["Close"] / df["Close"].iloc[0] * 100
        fig2.add_trace(go.Scatter(x=df.index, y=norm, name=name, mode="lines"))
    fig2.add_hline(y=100, line_dash="dash", line_color="gray", opacity=0.4)
    fig2.update_layout(**base_layout(450), yaxis_title="지수 (시작=100)")
    st.plotly_chart(fig2, use_container_width=True)

# ── 개별 종목 분석 ────────────────────────────────────────
elif mode == "개별 종목 분석":
    selected = st.sidebar.selectbox("종목 선택", list(STOCKS.keys()))
    ticker = STOCKS[selected]

    with st.spinner(f"{selected} 데이터 수집 중..."):
        df = load_data(ticker, start, end)

    if df.empty:
        st.warning("해당 기간 데이터가 없습니다.")
        st.stop()

    latest  = df["Close"].iloc[-1]
    prev    = df["Close"].iloc[-2] if len(df) > 1 else latest
    change  = latest - prev
    pct     = change / prev * 100
    p_ret   = (df["Close"].iloc[-1] / df["Close"].iloc[0] - 1) * 100
    avg_vol = df["Volume"].mean()

    st.title(f"📌 {selected}  ({ticker})")
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("현재가 (종가)",  f"{int(latest):,}원",           f"{change:+,.0f}원  {pct:+.2f}%")
    c2.metric("기간 수익률",    f"{p_ret:+.2f}%")
    c3.metric("기간 최고가",    f"{int(df['High'].max()):,}원")
    c4.metric("기간 최저가",    f"{int(df['Low'].min()):,}원")
    c5.metric("평균 거래량",    f"{int(avg_vol):,}")

    st.divider()

    ma_sel = st.multiselect("이동평균선", [5, 20, 60, 120], default=[20, 60])

    # 캔들스틱 + MA
    fig = go.Figure()
    fig.add_trace(go.Candlestick(
        x=df.index,
        open=df["Open"], high=df["High"],
        low=df["Low"],   close=df["Close"],
        name="주가",
        increasing_line_color="#ef4444",
        decreasing_line_color="#3b82f6",
    ))
    for ma in ma_sel:
        ma_vals = df["Close"].rolling(ma).mean()
        fig.add_trace(go.Scatter(
            x=df.index, y=ma_vals,
            name=f"MA{ma}",
            line=dict(color=MA_COLORS[ma], width=1.5),
        ))
    fig.update_layout(**base_layout(500), xaxis_rangeslider_visible=False, title="캔들스틱 차트")
    st.plotly_chart(fig, use_container_width=True)

    # 거래량
    vol_colors = [
        "#ef4444" if df["Close"].iloc[i] >= df["Open"].iloc[i] else "#3b82f6"
        for i in range(len(df))
    ]
    fig_v = go.Figure(go.Bar(x=df.index, y=df["Volume"], marker_color=vol_colors, name="거래량"))
    fig_v.update_layout(**base_layout(200), showlegend=False, title="거래량")
    st.plotly_chart(fig_v, use_container_width=True)

    # 데이터 테이블
    with st.expander("📋 원시 데이터"):
        disp = df[["Open", "High", "Low", "Close", "Volume"]].copy()
        disp.columns = ["시가", "고가", "저가", "종가", "거래량"]
        disp.index = disp.index.strftime("%Y-%m-%d")
        st.dataframe(disp.sort_index(ascending=False), use_container_width=True)

# ── 종목 비교 ──────────────────────────────────────────────
else:
    sel_list = st.sidebar.multiselect(
        "비교할 종목", list(STOCKS.keys()), default=list(STOCKS.keys())[:4]
    )

    if not sel_list:
        st.info("사이드바에서 종목을 선택하세요.")
        st.stop()

    with st.spinner("데이터 수집 중..."):
        all_data = load_all(start, end)

    st.title("🔍 종목 비교 분석")

    # 정규화 수익률 추이
    st.subheader("📈 정규화 수익률 추이 (시작=100)")
    fig = go.Figure()
    for name in sel_list:
        if name in all_data:
            df = all_data[name]
            norm = df["Close"] / df["Close"].iloc[0] * 100
            fig.add_trace(go.Scatter(x=df.index, y=norm, name=name, mode="lines"))
    fig.add_hline(y=100, line_dash="dash", line_color="gray", opacity=0.4)
    fig.update_layout(**base_layout(480), yaxis_title="지수 (시작=100)")
    st.plotly_chart(fig, use_container_width=True)

    st.divider()

    # 요약 테이블
    st.subheader("📊 종목별 주요 지표")
    rows = []
    for name in sel_list:
        if name not in all_data:
            continue
        df = all_data[name]
        latest = df["Close"].iloc[-1]
        prev   = df["Close"].iloc[-2] if len(df) > 1 else latest
        rows.append({
            "종목": name,
            "현재가 (원)":    f"{int(latest):,}",
            "전일 대비 (%)":  f"{(latest-prev)/prev*100:+.2f}%",
            "기간 수익률 (%)":f"{(df['Close'].iloc[-1]/df['Close'].iloc[0]-1)*100:+.2f}%",
            "기간 최고가 (원)":f"{int(df['High'].max()):,}",
            "기간 최저가 (원)":f"{int(df['Low'].min()):,}",
            "평균 거래량":    f"{int(df['Volume'].mean()):,}",
        })
    st.dataframe(pd.DataFrame(rows).set_index("종목"), use_container_width=True)

    st.divider()

    # 상관계수 히트맵
    if len(sel_list) >= 2:
        st.subheader("🔗 일별 수익률 상관계수")
        close_df = pd.DataFrame({
            name: all_data[name]["Close"]
            for name in sel_list if name in all_data
        })
        corr = close_df.pct_change().corr()
        fig_c = px.imshow(
            corr, text_auto=".2f",
            color_continuous_scale="RdBu_r", zmin=-1, zmax=1, aspect="auto",
        )
        fig_c.update_layout(height=420)
        st.plotly_chart(fig_c, use_container_width=True)
