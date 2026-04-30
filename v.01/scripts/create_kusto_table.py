import sys
sys.path.insert(0, 'C:/Users/Administrator/Documents/Telegram_PY')

from azure.kusto.data import KustoClient, KustoConnectionStringBuilder
import json

# 从 Azure CLI 获取 token
import subprocess
result = subprocess.run(
    ['az', 'account', 'get-access-token', '--resource', 'https://kusto.kusto.windows.net', '--output', 'json'],
    capture_output=True, text=True
)
token_data = json.loads(result.stdout)
access_token = token_data['accessToken']

# 连接配置
CLUSTER = "https://kvc-c0v65cwhjatw2wnpye.northeurope.kusto.windows.net"
DATABASE = "telegram_bot_db"

# 使用 access token 建立连接
kcsb = KustoConnectionStringBuilder.with_aad_user_token_authentication(CLUSTER, access_token)
client = KustoClient(kcsb)

# 建表 KQL 语句
create_table_kql = """
.create-merge table users (
    id: long,
    created_at: datetime,
    updated_at: datetime,
    status: int,
    remark: string,
    tg_id: long,
    tg_username: string,
    tg_name: string,
    tg_link: string,
    tg_avatar: string,
    tg_phone: string,
    tg_is_bot: bool,
    tg_reg_date: datetime,
    tg_last_online: datetime,
    tg_lang_code: string,
    tw_points: int,
    tw_consecutive: int,
    tw_details: string,
    tw_follow: bool,
    tw_verify: bool,
    tw_wheel: int,
    tw_claim: bool,
    tw_group_id: long,
    tw_group_name: string,
    tw_join_time: datetime,
    tw_leave_time: datetime,
    tw_role: string,
    tw_msg_count: int,
    tw_last_active: datetime,
    tw_is_muted: bool,
    tw_checkin_days: int,
    tw_checkin_log: dynamic,
    osc_id: long,
    osc_username: string,
    osc_name: string,
    osc_invite: string,
    osc_level: string,
    osc_balance: real,
    osc_account: string,
    osc_address: string,
    osc_realname: string,
    osc_reg_date: datetime,
    osc_login: datetime,
    osc_device: string,
    osc_location: string,
    osc_vip_expire: datetime,
    osc_last_login: datetime,
    osc_total_deposit: real,
    osc_total_withdraw: real,
    osc_ip: string,
    osc_referrer: string,
    osc_cs_note: string
)
"""

print("正在建立資料表...")
try:
    response = client.execute_mgmt(DATABASE, create_table_kql)
    print("資料表 'users' 建立成功！")
    print(response)
except Exception as e:
    print(f"錯誤: {e}")
    sys.exit(1)
