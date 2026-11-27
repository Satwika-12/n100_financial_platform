import sqlite3
import pandas as pd
import streamlit as st

DB_PATH = "n100_analytics.db"

def get_connection():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

@st.cache_data(ttl=600)
def get_companies():
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM companies", conn)
    conn.close()
    return df

@st.cache_data(ttl=600)
def get_ratios(ticker=None, year=None):
    conn = get_connection()
    query = "SELECT * FROM ratios WHERE 1=1"
    params = []
    if ticker:
        query += " AND ticker = ?"
        params.append(ticker)
    if year:
        query += " AND year = ?"
        params.append(year)
    df = pd.read_sql_query(query, conn, params=params)
    conn.close()
    return df

@st.cache_data(ttl=600)
def get_pl(ticker):
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM profit_loss WHERE ticker = ?", conn, params=[ticker])
    conn.close()
    return df

@st.cache_data(ttl=600)
def get_bs(ticker):
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM balance_sheet WHERE ticker = ?", conn, params=[ticker])
    conn.close()
    return df

@st.cache_data(ttl=600)
def get_cf(ticker):
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM cash_flow WHERE ticker = ?", conn, params=[ticker])
    conn.close()
    return df

@st.cache_data(ttl=600)
def get_sectors():
    conn = get_connection()
    df = pd.read_sql_query("SELECT DISTINCT sector FROM companies", conn)
    conn.close()
    return df['sector'].tolist()

@st.cache_data(ttl=600)
def get_peers(group_name):
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT * FROM companies WHERE sub_sector = ? OR sector = ?", 
        conn, 
        params=[group_name, group_name]
    )
    conn.close()
    return df

@st.cache_data(ttl=600)
def get_valuation(ticker):
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM valuation WHERE ticker = ?", conn, params=[ticker])
    conn.close()
    return df