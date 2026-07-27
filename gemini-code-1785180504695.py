import streamlit as st
import requests

# ==========================================
# CONSTANTES E REGRAS DO LUCRO REAL & ESTADOS
# ==========================================
ESTADOS_BR = [
    "AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT",
    "PA", "PB", "PE", "PI", "PR", "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO"
]

# Tabela de ICMS Interno Padrão por Estado (Valores aproximados vigentes)
ALICUOTAS_ICMS_ESTADUAL = {
    "SP": 18.0, "RJ": 22.0, "MG": 18.0, "RS": 17.0, "PR": 19.0, "SC": 17.0,
    "BA": 19.0, "PE": 20.5, "CE": 20.0, "GO": 19.0, "DF": 20.0, "ES": 17.0,
    "AM": 20.0, "MT": 17.0, "MS": 17.0, "PA": 19.0, "MA": 22.0, "PB": 20.0,
    "PI": 21.0, "RN": 20.0, "AL": 19.0, "SE": 19.0, "TO": 20.0, "RO": 17.5,
    "AC": 19.0, "AP": 18.0, "RR": 20.0
}

# Tabela simplificada de NCMs com ST e suas MVAs médias por Estado (Exemplo)
# Em ambiente de produção, estes dados viriam do motor fiscal da SEFAZ ou ERP.
DATABASE_ST_MVA = {
    "8481.80.95": {"tem_st": True, "mva": 40.0},  # Válvulas
    "9401.30.00": {"tem_st": False, "mva": 0.0},  # Assentos/Cadeiras
    "3917.21.00": {"tem_st": True, "mva": 35.0},  # Tubos de plástico
    "8544.49.00": {"tem_st": True, "mva": 45.0},  # Cabos elétricos
}

# ==========================================
# FUNÇÕES AUXILIARES DE CONSULTA
# ==========================================
def buscar_dados_ncm(ncm_codigo: str, uf_destino: str):
    """Consulta alíquotas do NCM via API pública do IBPT"""
    ncm_limpo = str(ncm_codigo).replace(".", "").replace("-", "").strip()
    url = f"https://api-ibpt.seunegocionanuvem.com.br/api_ibpt.php?codigo={ncm_limpo}&uf={uf_destino}"
    
    try:
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            data = response.json()
            if "nacionalfederal" in data:
                return {
                    "sucesso": True,
                    "descricao": data.get("descricao", "NCM Encontrado"),
                    "fed_nacional": float(data.get("nacionalfederal", 0.0)),
                    "estadual": float(data.get("estadual", 0.0))
                }
    except Exception:
        pass
    
    return {
        "sucesso": False,
        "descricao": "NCM não encontrado na API (Alíquotas padrão aplicadas)",
        "fed_nacional": 0.0,
        "estadual": ALICUOTAS_ICMS_ESTADUAL.get(uf_destino, 18.0)
    }

def calcular_aliquota_interestadual(uf_origem: str, uf_destino: str) -> float:
    """Define a alíquota de ICMS do remetente para o destinatário"""
    if uf_origem == uf_destino:
        return ALICUOTAS_ICMS_ESTADUAL.get(uf_origem, 18.0)
    
    # Regra Geral Interestadual (Resolução do Senado nº 22/1989)
    # Sul e Sudeste (exceto ES) enviando para Norte, Nordeste, Centro-Oeste e ES = 7%
    sul_sudeste_exceto_es = ["SP", "RJ", "MG", "PR", "RS", "SC"]
    if uf_origem in sul_sudeste_exceto_es and uf_destino not in sul_sudeste_exceto_es:
        return 7.0
    return 12.0

# ==========================================
# INTERFACE STREAMLIT
# ==========================================
st.set_page_config(page_title="Simulador Lucro Real & ST", layout="wide")

st.title("🏭 Simulador de Preço & Margem - Regime Lucro Real")
st.caption("Cálculo avançado considerando exclusão do ICMS da base do PIS/COFINS e Substituição Tributária (ICMS-ST).")

st.divider()

col_cad, col_fiscal = st.columns([1, 1.2])

with col_cad:
    st.subheader("1. Dados da Operação & Produto")
    
    codigo_int = st.text_input("Código Interno", value="PRD-882")
    ncm_input = st.text_input("NCM do Produto (8 dígitos)", value="8481.80.95")
    custo_base = st.number_input("Custo de Aquisição/Produção (R$)", min_value=0.01, value=150.00, step=10.0)
    
    c1, c2 = st.columns(2)
    with c1:
        uf_origem = st.selectbox("UF de Origem (Empresa)", ESTADOS_BR, index=ESTADOS_BR.index("SP"))
    with c2:
        uf_destino = st.selectbox("UF do Cliente / Destino", ESTADOS_BR, index=ESTADOS_BR.index("RJ"))

    # Botão para consultar NCM
    dados_ncm = buscar_dados_ncm(ncm_input, uf_destino)
    if dados_ncm["sucesso"]:
        st.success(f"**Descrição NCM:** {dados_ncm['descricao']}")
    else:
        st.warning(dados_ncm["descricao"])

with col_fiscal:
    st.subheader("2. Parâmetros Tributários (Lucro Real)")
    
    # Tributos federais Não-Cumulativos
    c_pis, c_cofins = st.columns(2)
    with c_pis:
        pis_pct = st.number_input("PIS Não-Cumulativo (%)", value=1.65, min_value=0.0)
    with c_cofins:
        cofins_pct = st.number_input("COFINS Não-Cumulativo (%)", value=7.60, min_value=0.0)

    # IPI
    ipi_pct = st.number_input("IPI (%)", value=float(dados_ncm["fed_nacional"]), min_value=0.0)

    # ICMS Próprio
    icms_proprio_pct = calcular_aliquota_interestadual(uf_origem, uf_destino)
    st.info(f"**Alíquota ICMS Próprio ({uf_origem} ➔ {uf_destino}):** {icms_proprio_pct:.1f}%")

    # Configuração da ST
    st.markdown("---")
    st.write("**Regra de Substituição Tributária (ICMS-ST)**")
    
    ncm_limpo = ncm_input.replace(".", "").replace("-", "").strip()
    st_default = DATABASE_ST_MVA.get(ncm_limpo, {"tem_st": False, "mva": 0.0})
    
    tem_st = st.checkbox("Aplicar ICMS-ST nesta Operação", value=st_default["tem_st"])
    
    if tem_st:
        c_mva, c_icms_int = st.columns(2)
        with c_mva:
            mva_pct = st.number_input("MVA / IVA-ST Ajustado (%)", value=st_default["mva"], min_value=0.0)
        with c_icms_int:
            icms_interno_destino_pct = st.number_input(
                f"ICMS Interno Destino ({uf_destino}) (%)", 
                value=ALICUOTAS_ICMS_ESTADUAL.get(uf_destino, 18.0)
            )
    else:
        mva_pct = 0.0
        icms_interno_destino_pct = 0.0

st.divider()

# ==========================================
# CÁLCULOS FINANCEIROS & FISCAIS
# ==========================================
st.subheader("3. Simulação de Preço e Margem de Lucro")

venda_modalidade = st.radio(
    "Modalidade de Cálculo:",
    ["Definir Preço de Venda Bruto", "Definir Margem Líquida Desejada (%)"],
    horizontal=True
)

if venda_modalidade == "Definir Preço de Venda Bruto":
    preco_venda = st.number_input("Preço de Venda da Mercadoria (R$)", min_value=0.01, value=300.00, step=10.0)
else:
    margem_desejada = st.number_input("Margem Líquida Desejada (%)", min_value=0.1, max_value=80.0, value=25.0)
    # Cálculo aproximado do preço necessário com base nos tributos incidentes
    aliquota_estimada_total = (icms_proprio_pct + pis_pct + cofins_pct + ipi_pct) / 100
    preco_venda = custo_base / (1 - (aliquota_estimada_total + (margem_desejada / 100)))

# --- DETALHAMENTO DOS TRIBUTOS ---
val_ipi = preco_venda * (ipi_pct / 100)
val_icms_proprio = preco_venda * (icms_proprio_pct / 100)

# Exclusão do ICMS da base de cálculo do PIS e da COFINS (Tese do Século)
base_pis_cofins = max(0.0, preco_venda - val_icms_proprio)
val_pis = base_pis_cofins * (pis_pct / 100)
val_cofins = base_pis_cofins * (cofins_pct / 100)

# Cálculo da Substituição Tributária (ICMS-ST)
if tem_st:
    # Base ST = (Valor do Produto + IPI) * (1 + MVA)
    base_st = (preco_venda + val_ipi) * (1 + (mva_pct / 100))
    icms_bruto_st = base_st * (icms_interno_destino_pct / 100)
    val_icms_st = max(0.0, icms_bruto_st - val_icms_proprio)
else:
    base_st = 0.0
    val_icms_st = 0.0

# Valor Total da Nota Fiscal (Preço + IPI + ST se cobrado do cliente)
valor_total_nf = preco_venda + val_ipi + val_icms_st

# Resultado Financeiro Líquido para a Empresa
total_impostos_proprios = val_icms_proprio + val_pis + val_cofins + val_ipi
lucro_liquido = preco_venda - custo_base - total_impostos_proprios
margem_liquida_pct = (lucro_liquido / preco_venda) * 100 if preco_venda > 0 else 0

# --- CARD DE EXIBIÇÃO ---
st.divider()

res1, res2, res3 = st.columns(3)

with res1:
    st.metric("Total da Nota Fiscal (com IPI/ST)", f"R$ {valor_total_nf:.2f}")
    st.metric("Preço Líquido de Venda", f"R$ {preco_venda:.2f}")
    st.metric("Custo do Produto", f"R$ {custo_base:.2f}")

with res2:
    st.metric("Lucro Líquido Real", f"R$ {lucro_liquido:.2f}")
    st.metric("Margem Líquida sobre Venda", f"{margem_liquida_pct:.2f}%")

with res3:
    st.markdown("### 📊 Detalhamento dos Impostos")
    st.write(f"- **ICMS Próprio ({icms_proprio_pct}%):** R$ {val_icms_proprio:.2f}")
    st.write(f"- **PIS (1,65% - s/ base líquida):** R$ {val_pis:.2f}")
    st.write(f"- **COFINS (7,60% - s/ base líquida):** R$ {val_cofins:.2f}")
    st.write(f"- **IPI ({ipi_pct}%):** R$ {val_ipi:.2f}")
    if tem_st:
        st.write(f"- **ICMS-ST A Recolher:** R$ {val_icms_st:.2f} *(Base ST: R$ {base_st:.2f})*")