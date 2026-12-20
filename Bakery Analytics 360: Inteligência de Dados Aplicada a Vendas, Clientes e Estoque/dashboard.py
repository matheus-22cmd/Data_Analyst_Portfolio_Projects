import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from scipy import stats

# =========================================================
# 1. CONFIGURAÇÃO DA PÁGINA
# =========================================================
st.set_page_config(
    page_title="Bakery Analytics | Desperdício & Lucratividade",
    page_icon="🥐",
    layout="wide",
    initial_sidebar_state="expanded",
)
# =========================================================
# 2. CARREGAMENTO E PREPARAÇÃO DOS DADOS (CACHE)
# =========================================================
@st.cache_data
def load_data(file_path: str = "bakery_sales_dataset.csv") -> pd.DataFrame:
    df = pd.read_csv('bakery_sales_dataset.csv')

    # Padronização de tipos numéricos
    colunas_float = [
        "Unit_Price",
        "Cost_Price",
        "Selling_Price",
        "Total_Bill",
        "Discount_Percentage",
        "Waste_Pct",
        "Profit",
        "Customer_Rating",
        "Temperature",
    ]
    for col in colunas_float:
        if col in df.columns:
            df[col] = df[col].astype("float64")

    colunas_int = [
        "Quantity",
        "Units_Produced",
        "Units_Sold",
        "Unsold_Units",
        "Stock_Available",
        "Shelf_Life_Days",
        "Hour",
        "Year",
    ]
    for col in colunas_int:
        if col in df.columns:
            df[col] = df[col].astype("int64")

    # Ordenação categórica
    dias_ordenados = [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    ]
    perish_order = [ "Low", "Medium", "High", "Very High"]

    df["Day_of_Week"] = pd.Categorical(
        df["Day_of_Week"], categories=dias_ordenados, ordered=True
    )
    df["Perishability"] = pd.Categorical(
        df["Perishability"], categories=perish_order, ordered=True
    )

    # Colunas auxiliares de margem
    df["Margem_Unitaria_Cheia"] = df["Unit_Price"] - df["Cost_Price"]
    df["Margem_Unitaria_Efetiva"] = df["Selling_Price"] - df["Cost_Price"]

    # Faixas de temperatura
    bins_temp = [-float("inf"), 15, 22, 28, float("inf")]
    labels_temp = [
        "Frio (<15°C)",
        "Ameno (15-22°C)",
        "Quente (22-28°C)",
        "Muito Quente (>28°C)",
    ]
    df["Temp_Range"] = pd.cut(
        df["Temperature"], bins=bins_temp, labels=labels_temp, right=False
    )

    return df
# =========================================================
# 3. UPLOAD OU LEITURA LOCAL
# =========================================================
st.sidebar.header("⚙️ Fonte de Dados & Filtros")
uploaded_file = st.sidebar.file_uploader(
    "Carregar dataset (.csv)", type=["csv"]
)

try:
    if uploaded_file is not None:
        df_raw = load_data(uploaded_file)
    else:
        df_raw = load_data("bakery_sales.csv")
except FileNotFoundError:
    # No Google Colab, se o arquivo não estiver na raiz, tentamos herdar a variável global 'df' já carregada
    if 'df' in globals():
        df_raw = globals()['df'].copy()
        st.sidebar.info("ℹ️ Dataset carregado automaticamente a partir da memória do notebook Colab.")
    else:
        st.warning(
            "⚠️ Arquivo `bakery_sales.csv` não encontrado no diretório raiz. "
            "Faça o upload do dataset na barra lateral para iniciar."
        )
        st.stop()

# =========================================================
# 4. FILTROS GLOBAIS (SIDEBAR)
# =========================================================
lojas = sorted(df_raw["Store_ID"].unique())
anos = sorted(df_raw["Year"].unique())
estacoes = sorted(df_raw["Season"].unique())


sel_lojas = st.sidebar.multiselect("Franquia (Store_ID)", lojas, default=lojas)
sel_anos = st.sidebar.multiselect("Ano (Year)", anos, default=anos)
sel_estacoes = st.sidebar.multiselect(
    "Estação (Season)", estacoes, default=estacoes
)
df_filtered = df_raw[
    (df_raw["Store_ID"].isin(sel_lojas))
    & (df_raw["Year"].isin(sel_anos))
    & (df_raw["Season"].isin(sel_estacoes))
].copy()

if df_filtered.empty:
    st.error("Nenhum dado encontrado para os filtros selecionados.")
    st.stop()

# Visão deduplicada no nível do Lote (Date x Store_ID x Product)
df_lotes = df_filtered.drop_duplicates(subset=["Date", "Store_ID", "Product"]).copy()
df_lotes["Unsold_Units"] = df_lotes["Units_Produced"] - df_lotes["Units_Sold"]
df_lotes["Waste_Cost_Real"] = df_lotes["Unsold_Units"] * df_lotes["Cost_Price"]

num_anos = max(1, df_filtered["Year"].nunique())
# =========================================================
# 5. CABEÇALHO E KPIs EXECUTIVOS
# =========================================================
st.title("🥐 Painel Executivo: Operações, Desperdício e Lucratividade")
st.markdown(
    "Diagnóstico consolidado das franquias considerando a separação entre "
    "**transações (`Order_ID`)** e **lotes diários de produção (`Date × Store_ID × Product`)**."
)

faturamento_total = df_filtered["Total_Bill"].sum()
profit_total = df_filtered["Profit"].sum()
margem_global = (
    (profit_total / faturamento_total * 100) if faturamento_total > 0 else 0
)

total_produzido = df_lotes["Units_Produced"].sum()
total_descartado = df_lotes["Unsold_Units"].sum()
waste_pct_ponderado = (
    (total_descartado / total_produzido * 100) if total_produzido > 0 else 0
)
custo_desperdicio_total = df_lotes["Waste_Cost_Real"].sum()
custo_desperdicio_anual = custo_desperdicio_total / num_anos

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Faturamento Total", f"R$ {faturamento_total:,.2f}")
col2.metric(
    "Lucro Líquido (Profit)",
    f"R$ {profit_total:,.2f}",
    f"Margem: {margem_global:.1f}%",
)
col3.metric(
    "Taxa Descarte Ponderada",
    f"{waste_pct_ponderado:.2f}%",
    f"{total_descartado:,.0f} un. perdidas",
    delta_color="inverse",
)
col4.metric(
    "Custo Desperdício (Total)",
    f"R$ {custo_desperdicio_total:,.2f}",
    delta_color="inverse",
)
col5.metric(
    "Custo Desperdício / Ano",
    f"R$ {custo_desperdicio_anual:,.2f}",
    delta_color="inverse",
)

st.divider()
# =========================================================
# 6. ABAS DE ANÁLISE DE NEGÓCIO
# =========================================================
tab1, tab2, tab3, tab4 = st.tabs(
    [
        "📉 1. Desperdício & Perecibilidade",
        "🏪 2. Financeiro & Lojas",
        "👥 3. Fidelidade & Demografia",
        "🌦️ 4. Clima & Promoções Festivas",
    ]
)

# ---------------------------------------------------------
# ABA 1: DESPERDÍCIO, VALIDADE, ARMAZENAMENTO E PERECIBILIDADE
# ---------------------------------------------------------
with tab1:
    st.subheader(
        "Diagnóstico de Desperdício Ponderado, Armazenamento e Perecibilidade"
    )

    # Ranking de produtos
    ranking_prod = (
        df_lotes.groupby(
            ["Product", "Category", "Storage_Type", "Perishability"],
            observed=False,
        )
        .agg(
            Shelf_Life_Days=("Shelf_Life_Days", "first"),
            Total_Produced=("Units_Produced", "sum"),
            Total_Unsold=("Unsold_Units", "sum"),
            Custo_Perda=("Waste_Cost_Real", "sum"),
        )
        .reset_index()
    )
    ranking_prod["Waste_Pct_Weighted"] = (
        ranking_prod["Total_Unsold"] / ranking_prod["Total_Produced"]
    ) * 100

    c1, c2 = st.columns(2)

    with c1:
        # Gráfico: Storage_Type x Waste_Pct_Weighted
        storage_df = (
            df_lotes.groupby("Storage_Type")
            .agg(
                Produced=("Units_Produced", "sum"),
                Unsold=("Unsold_Units", "sum"),
            )
            .reset_index()
        )
        storage_df["Waste_Pct_Weighted"] = (
            storage_df["Unsold"] / storage_df["Produced"]
        ) * 100
        storage_df = storage_df.sort_values(
            "Waste_Pct_Weighted", ascending=False
        )

        fig_storage = px.bar(
            storage_df,
            x="Storage_Type",
            y="Waste_Pct_Weighted",
            text=storage_df["Waste_Pct_Weighted"].apply(lambda x: f"{x:.2f}%"),
            color="Waste_Pct_Weighted",
            color_continuous_scale="Reds",
            title="Taxa Ponderada de Desperdício (%) por Tipo de Armazenamento",
            labels={
                "Storage_Type": "Armazenamento",
                "Waste_Pct_Weighted": "Descarte (%)",
            },
        )
        fig_storage.update_traces(textposition="outside")
        fig_storage.update_layout(showlegend=False, coloraxis_showscale=False)
        st.plotly_chart(fig_storage, use_container_width=True)

    with c2:
        # Gráfico: Perishability x Waste_Pct_Weighted
        perish_df = (
            df_lotes.groupby("Perishability", observed=False)
            .agg(
                Produced=("Units_Produced", "sum"),
                Unsold=("Unsold_Units", "sum"),
            )
            .reset_index()
        )
        perish_df["Waste_Pct_Weighted"] = (
            perish_df["Unsold"] / perish_df["Produced"]
        ) * 100

        fig_perish = px.bar(
            perish_df,
            x="Perishability",
            y="Waste_Pct_Weighted",
            text=perish_df["Waste_Pct_Weighted"].apply(lambda x: f"{x:.2f}%"),
            color="Waste_Pct_Weighted",
            color_continuous_scale="OrRd",
            title="Taxa Ponderada de Desperdício (%) por Grau de Perecibilidade",
            labels={
                "Perishability": "Perecibilidade",
                "Waste_Pct_Weighted": "Descarte (%)",
            },
        )
        fig_perish.update_traces(textposition="outside")
        fig_perish.update_layout(showlegend=False, coloraxis_showscale=False)
        st.plotly_chart(fig_perish, use_container_width=True)

    c3, c4 = st.columns(2)

    with c3:
        # Heatmap: Dia da Semana x Tipo de Armazenamento
        piv_dow = df_lotes.pivot_table(
            index="Day_of_Week",
            columns="Storage_Type",
            values=["Unsold_Units", "Units_Produced"],
            aggfunc="sum",
            observed=False,
        )
        taxa_dow = (
            piv_dow["Unsold_Units"] / piv_dow["Units_Produced"]
        ) * 100

        fig_hm_dow = px.imshow(
            taxa_dow,
            text_auto=".2f",
            color_continuous_scale="Reds",
            title="Descarte (%) Cruzado: Dia da Semana vs. Armazenamento",
            labels={"x": "Armazenamento", "y": "Dia da Semana", "color": "%"},
        )
        st.plotly_chart(fig_hm_dow, use_container_width=True)

    with c4:
        # Heatmap: Armazenamento x Perecibilidade
        piv_sp = df_lotes.pivot_table(
            index="Storage_Type",
            columns="Perishability",
            values=["Unsold_Units", "Units_Produced"],
            aggfunc="sum",
            observed=False,
        )
        taxa_sp = (piv_sp["Unsold_Units"] / piv_sp["Units_Produced"]) * 100

        fig_hm_sp = px.imshow(
            taxa_sp,
            text_auto=".2f",
            color_continuous_scale="YlOrRd",
            title="Descarte (%) Cruzado: Armazenamento vs. Perecibilidade",
            labels={"x": "Perecibilidade", "y": "Armazenamento", "color": "%"},
        )
        st.plotly_chart(fig_hm_sp, use_container_width=True)

    # Top 10 Produtos
    corr_sl = ranking_prod["Shelf_Life_Days"].corr(
        ranking_prod["Waste_Pct_Weighted"]
    )
    st.info(
        f"📌 **Correlação de Pearson (`Shelf_Life_Days` vs. `Waste_Pct_Weighted`):** `{corr_sl:.2f}`"
    )
    st.markdown("#### Top 10 Produtos com Maior Impacto Financeiro de Descarte")
    st.dataframe(
        ranking_prod.sort_values("Custo_Perda", ascending=False)
        .head(10)
        .style.format(
            {
                "Shelf_Life_Days": "{:.0f}",
                "Waste_Pct_Weighted": "{:.2f}%",
                "Custo_Perda": "R$ {:,.2f}",
                "Total_Produced": "{:,.0f}",
                "Total_Unsold": "{:,.0f}",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )
# ---------------------------------------------------------
# ABA 2: CUSTO DO DESALINHAMENTO E LUCRO POR LOJA
# ---------------------------------------------------------
with tab2:
    st.subheader("Custo Anual do Desalinhamento e Rentabilidade por Franquia")

    desp_loja = (
        df_lotes.groupby(["Store_ID", "Year"])
        .agg(
            Waste_Cost_Ano=("Waste_Cost_Real", "sum"),
            Produced_Ano=("Units_Produced", "sum"),
            Unsold_Ano=("Unsold_Units", "sum"),
        )
        .reset_index()
        .groupby("Store_ID")
        .agg(
            Custo_Desalinhamento_Anual=("Waste_Cost_Ano", "mean"),
            Produced_Medio=("Produced_Ano", "mean"),
            Unsold_Medio=("Unsold_Ano", "mean"),
        )
        .reset_index()
    )

    prof_loja = (
        df_filtered.groupby(["Store_ID", "Year"])["Profit"]
        .sum()
        .reset_index()
        .groupby("Store_ID")
        .agg(
            Profit_Anual_Medio=("Profit", "mean"),
            Profit_Total=("Profit", "sum"),
        )
        .reset_index()
    )

    resumo_lojas = pd.merge(prof_loja, desp_loja, on="Store_ID")
    resumo_lojas["Waste_Pct_Weighted"] = (
        resumo_lojas["Unsold_Medio"] / resumo_lojas["Produced_Medio"]
    ) * 100
    resumo_lojas["Profit_Potencial"] = (
        resumo_lojas["Profit_Anual_Medio"]
        + resumo_lojas["Custo_Desalinhamento_Anual"]
    )
    resumo_lojas["Retencao_Lucro_%"] = (
        resumo_lojas["Profit_Anual_Medio"] / resumo_lojas["Profit_Potencial"]
    ) * 100
    resumo_lojas = resumo_lojas.sort_values(
        "Profit_Anual_Medio", ascending=False
    )

    loja_campea = resumo_lojas.iloc[0]
    st.success(
        f"🏆 **Loja Líder em Lucratividade:** `{loja_campea['Store_ID']}` — "
        f"Profit Médio Anual de **R$ {loja_campea['Profit_Anual_Medio']:,.2f}** "
        f"(Retenção de Lucro Potencial: **{loja_campea['Retencao_Lucro_%']:.2f}%**)"
    )

    col_l1, col_l2 = st.columns(2)

    with col_l1:
        fig_profit = px.bar(
            resumo_lojas,
            x="Store_ID",
            y=["Profit_Anual_Medio", "Custo_Desalinhamento_Anual"],
            barmode="group",
            title="Profit Anual Médio vs. Custo Anual de Desperdício por Loja",
            labels={
                "value": "Valor Anual (R$)",
                "Store_ID": "Franquia",
                "variable": "Métrica",
            },
            color_discrete_map={
                "Profit_Anual_Medio": "#2E7D32",
                "Custo_Desalinhamento_Anual": "#C62828",
            },
        )
        st.plotly_chart(fig_profit, use_container_width=True)

    with col_l2:
        perda_perish_loja = (
            df_lotes.pivot_table(
                index="Store_ID",
                columns="Perishability",
                values="Waste_Cost_Real",
                aggfunc="sum",
                observed=False,
            )
            / num_anos
        )
        fig_hm_loja = px.imshow(
            perda_perish_loja,
            text_auto=",.0f",
            color_continuous_scale="Reds",
            title="Custo Anual do Descarte (R$) por Loja e Perecibilidade",
            labels={"x": "Perecibilidade", "y": "Franquia", "color": "R$/Ano"},
        )
        st.plotly_chart(fig_hm_loja, use_container_width=True)

    st.dataframe(
        resumo_lojas[
            [
                "Store_ID",
                "Profit_Anual_Medio",
                "Custo_Desalinhamento_Anual",
                "Profit_Potencial",
                "Waste_Pct_Weighted",
                "Retencao_Lucro_%",
            ]
        ].style.format(
            {
                "Profit_Anual_Medio": "R$ {:,.2f}",
                "Custo_Desalinhamento_Anual": "R$ {:,.2f}",
                "Profit_Potencial": "R$ {:,.2f}",
                "Waste_Pct_Weighted": "{:.2f}%",
                "Retencao_Lucro_%": "{:.2f}%",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

# ---------------------------------------------------------
# ABA 3: FIDELIDADE E PERFIL DEMOGRÁFICO
# ---------------------------------------------------------
with tab3:
    st.subheader("Análise do Programa de Fidelidade & Comportamento Demográfico")

    fid_df = (
        df_filtered.groupby("Loyalty_Member")
        .agg(
            Clientes_Unicos=("Customer_ID", "nunique"),
            Pedidos=("Order_ID", "count"),
            Faturamento=("Total_Bill", "sum"),
            Ticket_Medio=("Total_Bill", "mean"),
            Cesta_Media=("Quantity", "mean"),
            Profit_Medio=("Profit", "mean"),
        )
        .reset_index()
    )
    fid_df["Share_Faturamento_%"] = (
        fid_df["Faturamento"] / fid_df["Faturamento"].sum()
    ) * 100

    ltv_cli = (
        df_filtered.groupby(["Customer_ID", "Loyalty_Member"])
        .agg(LTV=("Total_Bill", "sum"), Freq=("Order_ID", "count"))
        .reset_index()
    )

    # Teste T
    m_bill = df_filtered[df_filtered["Loyalty_Member"] == "Yes"]["Total_Bill"]
    nm_bill = df_filtered[df_filtered["Loyalty_Member"] == "No"]["Total_Bill"]
    p_bill = 1.0
    if not m_bill.empty and not nm_bill.empty:
        _, p_bill = stats.ttest_ind(m_bill, nm_bill, equal_var=False)

    m_ltv = ltv_cli[ltv_cli["Loyalty_Member"] == "Yes"]["LTV"]
    nm_ltv = ltv_cli[ltv_cli["Loyalty_Member"] == "No"]["LTV"]
    p_ltv = 1.0
    if not m_ltv.empty and not nm_ltv.empty:
        _, p_ltv = stats.ttest_ind(m_ltv, nm_ltv, equal_var=False)

    cf1, cf2 = st.columns([1.2, 1])

    with cf1:
        st.markdown("#### Comparativo: Membros vs. Não Membros")
        st.dataframe(
            fid_df.style.format(
                {
                    "Faturamento": "R$ {:,.2f}",
                    "Ticket_Medio": "R$ {:,.2f}",
                    "Cesta_Media": "{:.2f}",
                    "Profit_Medio": "R$ {:,.2f}",
                    "Share_Faturamento_%": "{:.1f}%",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )
        st.caption(
            f"Teste t (p-value): Ticket Médio = `{p_bill:.4e}` | LTV = `{p_ltv:.4e}` "
            f"(Frequéncia média por ID sintético: `{ltv_cli['Freq'].mean():.2f}` pedidos)"
        )

    with cf2:
        fig_fid = px.pie(
            fid_df,
            names="Loyalty_Member",
            values="Faturamento",
            hole=0.45,
            title="Participação no Faturamento por Fidelidade",
            color="Loyalty_Member",
            color_discrete_map={"Yes": "#1565C0", "No": "#90CAF9"},
        )
        st.plotly_chart(fig_fid, use_container_width=True)

    st.divider()
    st.markdown("#### Perfil Demográfico por Temporada e Segmento")

    cd1, cd2 = st.columns(2)
    with cd1:
        seg_time = (
            df_filtered.groupby(["Season", "Customer_Segment"], observed=False)[
                "Total_Bill"
            ]
            .sum()
            .reset_index()
        )
        fig_seg = px.bar(
            seg_time,
            x="Season",
            y="Total_Bill",
            color="Customer_Segment",
            barmode="group",
            title="Faturamento por Período Temporada e Segmento de Cliente",
            labels={"Time": "Período", "Total_Bill": "Faturamento (R$)"},
        )
        st.plotly_chart(fig_seg, use_container_width=True)

    with cd2:
        piv_idade = df_filtered.pivot_table(
            index="Hour",
            columns="Day_of_Week",
            values="Customer_Age",
            aggfunc="mean",
            observed=False,
        )
        fig_idade = px.imshow(
            piv_idade,
            text_auto=".1f",
            color_continuous_scale="Blues",
            title="Idade Média dos Clientes por Hora (Hour) e Dia da Semana",
            labels={"x": "Dia da Semana", "y": "Hora", "color": "Idade"},
        )
        st.plotly_chart(fig_idade, use_container_width=True)

# ---------------------------------------------------------
# ABA 4: CLIMA, SAZONALIDADE E PROMOÇÕES EM FESTIVAIS
# ---------------------------------------------------------
with tab4:
    st.subheader("Sensibilidade Climática e Rentabilidade em Períodos Festivos")

    cc1, cc2 = st.columns(2)
    with cc1:
        piv_season = df_filtered.pivot_table(
            index="Category",
            columns="Season",
            values="Quantity",
            aggfunc="sum",
            fill_value=0,
        )
        fig_season = px.imshow(
            piv_season,
            text_auto=",.0f",
            color_continuous_scale="YlGnBu",
            title="Unidades Vendidas (Quantity): Categoria vs. Estação",
            labels={"x": "Estação", "y": "Categoria", "color": "Unidades"},
        )
        st.plotly_chart(fig_season, use_container_width=True)

    with cc2:
        piv_temp = df_filtered.pivot_table(
            index="Temp_Range",
            columns="Category",
            values="Quantity",
            aggfunc="sum",
            observed=False,
            fill_value=0,
        )
        fig_temp = px.imshow(
            piv_temp,
            text_auto=",.0f",
            color_continuous_scale="Oranges",
            title="Unidades Vendidas (Quantity): Temperatura vs. Categoria",
            labels={"x": "Categoria", "y": "Temperatura", "color": "Unidades"},
        )
        st.plotly_chart(fig_temp, use_container_width=True)

    st.divider()
    st.markdown("#### Impacto das Promoções em Períodos Festivos (`Festival`)")

    fest_df = (
        df_filtered.groupby(["Festival", "Promotion_Applied"], observed=False)
        .agg(
            Pedidos=("Order_ID", "count"),
            Volume_Vendido=("Quantity", "sum"),
            Faturamento=("Total_Bill", "sum"),
            Profit_Total=("Profit", "sum"),
            Desconto_Medio_Pct=("Discount_Percentage", "mean"),
            Margem_Cheia_Unit=("Margem_Unitaria_Cheia", "mean"),
            Margem_Efetiva_Unit=("Margem_Unitaria_Efetiva", "mean"),
        )
        .reset_index()
    )
    fest_df["Margem_Global_%"] = (
        fest_df["Profit_Total"] / fest_df["Faturamento"]
    ) * 100

    st.dataframe(
        fest_df.style.format(
            {
                "Pedidos": "{:,.0f}",
                "Volume_Vendido": "{:,.0f}",
                "Faturamento": "R$ {:,.2f}",
                "Profit_Total": "R$ {:,.2f}",
                "Desconto_Medio_Pct": "{:.2f}%",
                "Margem_Cheia_Unit": "R$ {:.2f}",
                "Margem_Efetiva_Unit": "R$ {:.2f}",
                "Margem_Global_%": "{:.2f}%",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

    promo_fest = (
        df_filtered[(df_filtered["Festival"] != "Regular Day") & (df_filtered["Promotion_Applied"] == "Yes")]
        .groupby("Promotion_Type", observed=False)
        .agg(
            Pedidos=("Order_ID", "count"),
            Volume=("Quantity", "sum"),
            Faturamento=("Total_Bill", "sum"),
            Profit_Total=("Profit", "sum"),
            Desconto_Medio_Pct=("Discount_Percentage", "mean"),
        )
        .reset_index()
    )

    if not promo_fest.empty:
        promo_fest["Margem_%"] = (
            promo_fest["Profit_Total"] / promo_fest["Faturamento"]
        ) * 100
        fig_promo = px.bar(
            promo_fest.sort_values("Profit_Total", ascending=False),
            x="Promotion_Type",
            y="Profit_Total",
            text=promo_fest["Margem_%"].apply(
                lambda m: f"Margem: {m:.1f}%"
            ),
            color="Margem_%",
            color_continuous_scale="Greens",
            title="Lucro Líquido (Profit) e Margem (%) por Mecânica Promocional nos Festivais",
            labels={                "Promotion_Type": "Tipo de Promoção",
                "Profit_Total": "Profit Total (R$)",
            },
        )
        fig_promo.update_traces(textposition="outside")
        st.plotly_chart(fig_promo, use_container_width=True)

