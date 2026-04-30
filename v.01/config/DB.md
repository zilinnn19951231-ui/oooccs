# 用戶資料庫字段定義

## 通用字段 (General)

## 通用字段 (General)

| 中文名稱 | 英文代碼 | 類型 | 說明 |
|---------|---------|------|------|
| 編號 | id | bigint | 主鍵，自增 |
| 建立時間 | created_at | datetime | 記錄創建時間 |
| 更新時間 | updated_at | datetime | 記錄最後更新時間 |
| 狀態 | status | tinyint | 0=停用, 1=啟用, 2=封鎖 |
| 備註 | remark | text | 備註資訊 |

---

## TG（Telegram 真實飛機詳情）

| 中文名稱 | 英文代碼 | 類型 | 說明 |
|---------|---------|------|------|
| TG_編號 | tg_id | bigint | Telegram 用戶ID |
| TG_用戶 | tg_username | varchar | Telegram 用戶名 |
| TG_姓名 | tg_name | varchar | Telegram 顯示名稱 |
| TG_連結 | tg_link | varchar | Telegram 個人連結 |
| TG_頭像 | tg_avatar | varchar | 頭像URL |
| TG_電話 | tg_phone | varchar | 綁定電話 |
| TG_是否機器人 | tg_is_bot | boolean | 是否為機器人帳號 |
| TG_註冊時間 | tg_reg_date | datetime | Telegram 註冊時間 |
| TG_最後在線 | tg_last_online | datetime | 最後在線時間 |
| TG_語言代碼 | tg_lang_code | varchar | 語言代碼 (如 zh-TW) |

---

## TW（話題團體詳情）

| 中文名稱 | 英文代碼 | 類型 | 說明 |
|---------|---------|------|------|
| Tw_積分 | tw_points | int | 群組積分 |
| Tw_連續 | tw_consecutive | int | 連續天數 |
| Tw_詳情 | tw_details | text | 群組詳情描述 |
| Tw_追蹤 | tw_follow | boolean | 是否有關注群組 |
| Tw_驗證 | tw_verify | boolean | 是否經過驗證 |
| Tw_轉盤 | tw_wheel | int | 轉盤次數 |
| Tw_領取 | tw_claim | boolean | 是否已領取獎勵 |
| Tw_群組ID | tw_group_id | bigint | 群組ID |
| Tw_群組名稱 | tw_group_name | varchar | 群組名稱 |
| Tw_入群時間 | tw_join_time | datetime | 加入群組時間 |
| Tw_退群時間 | tw_leave_time | datetime | 退出群組時間 |
| Tw_群內角色 | tw_role | varchar | 角色：普通/管理/群主 |
| Tw_群內發言數 | tw_msg_count | int | 群內發言總數 |
| Tw_群內最後活動時間 | tw_last_active | datetime | 群內最後活動時間 |
| Tw_是否被禁言 | tw_is_muted | boolean | 是否被禁言 |
| Tw_連續簽到天數 | tw_checkin_days | int | 連續簽到天數 |
| Tw_簽到記錄 | tw_checkin_log | json | 簽到記錄JSON |

---

## OSC（娛樂城詳情）

| 中文名稱 | 英文代碼 | 類型 | 說明 |
|---------|---------|------|------|
| OSC_編號 | osc_id | bigint | 娛樂城用戶ID |
| OSC_用戶 | osc_username | varchar | 娛樂城用戶名 |
| OSC_姓名 | osc_name | varchar | 真名 |
| OSC_邀請 | osc_invite | varchar | 邀請碼 |
| OSC_等級 | osc_level | varchar | 會員等級 |
| OSC_餘額 | osc_balance | decimal | 賬戶餘額 |
| OSC_賬戶 | osc_account | varchar | 銀行賬戶 |
| OSC_位址 | osc_address | text | 位址 |
| OSC_實名 | osc_realname | varchar | 實名認證姓名 |
| OSC_註冊 | osc_reg_date | datetime | 註冊時間 |
| OSC_登錄 | osc_login | datetime | 最後登入時間 |
| OSC_裝置 | osc_device | varchar | 使用裝置資訊 |
| OSC_位置 | osc_location | varchar | 所在地區 |
| OSC_VIP到期日 | osc_vip_expire | date | VIP到期日 |
| OSC_最後登入時間 | osc_last_login | datetime | 最後登入時間 |
| OSC_總存款 | osc_total_deposit | decimal | 總存款金額 |
| OSC_總提款 | osc_total_withdraw | decimal | 總提款金額 |
| OSC_IP位置 | osc_ip | varchar | 最後登錄IP |
| OSC_推薦人 | osc_referrer | varchar | 推薦人ID |
| OSC_客服備註 | osc_cs_note | text | 客服備註 |

---

## Kusto (Azure Data Explorer) 連接配置

**集群端點：**
- 查詢端點：`https://kvc-c0v65cwhjatw2wnpye.northeurope.kusto.windows.net`
- 攝取端點：`https://ingest-kvc-c0v65cwhjatw2wnpye.northeurope.kusto.windows.net`
- 區域：`northeurope`
- 資料庫：`telegram_bot_db`

**配置文件：** `telegram-bot/config/Kusto配置.json`

---

## KQL 建表語句參考

```kql
.create table users (
    // 通用字段
    id: long,
    created_at: datetime,
    updated_at: datetime,
    status: int,
    remark: string,
    
    // TG 字段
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
    
    // TW 字段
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
    
    // OSC 字段
    osc_id: long,
    osc_username: string,
    osc_name: string,
    osc_invite: string,
    osc_level: string,
    osc_balance: decimal,
    osc_account: string,
    osc_address: string,
    osc_realname: string,
    osc_reg_date: datetime,
    osc_login: datetime,
    osc_device: string,
    osc_location: string,
    osc_vip_expire: date,
    osc_last_login: datetime,
    osc_total_deposit: decimal,
    osc_total_withdraw: decimal,
    osc_ip: string,
    osc_referrer: string,
    osc_cs_note: string
)
```

---

## SQL 建表語句參考

```sql
CREATE TABLE users (
    -- 通用字段
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    status TINYINT DEFAULT 1,
    remark TEXT,
    
    -- TG 字段
    tg_id BIGINT,
    tg_username VARCHAR(255),
    tg_name VARCHAR(255),
    tg_link VARCHAR(255),
    tg_avatar VARCHAR(500),
    tg_phone VARCHAR(50),
    tg_is_bot BOOLEAN DEFAULT FALSE,
    tg_reg_date DATETIME,
    tg_last_online DATETIME,
    tg_lang_code VARCHAR(10),
    
    -- TW 字段
    tw_points INT DEFAULT 0,
    tw_consecutive INT DEFAULT 0,
    tw_details TEXT,
    tw_follow BOOLEAN DEFAULT FALSE,
    tw_verify BOOLEAN DEFAULT FALSE,
    tw_wheel INT DEFAULT 0,
    tw_claim BOOLEAN DEFAULT FALSE,
    tw_group_id BIGINT,
    tw_group_name VARCHAR(255),
    tw_join_time DATETIME,
    tw_leave_time DATETIME,
    tw_role VARCHAR(20) DEFAULT '普通',
    tw_msg_count INT DEFAULT 0,
    tw_last_active DATETIME,
    tw_is_muted BOOLEAN DEFAULT FALSE,
    tw_checkin_days INT DEFAULT 0,
    tw_checkin_log JSON,
    
    -- OSC 字段
    osc_id BIGINT,
    osc_username VARCHAR(255),
    osc_name VARCHAR(255),
    osc_invite VARCHAR(100),
    osc_level VARCHAR(50),
    osc_balance DECIMAL(15,2) DEFAULT 0,
    osc_account VARCHAR(255),
    osc_address TEXT,
    osc_realname VARCHAR(255),
    osc_reg_date DATETIME,
    osc_login DATETIME,
    osc_device VARCHAR(255),
    osc_location VARCHAR(100),
    osc_vip_expire DATE,
    osc_last_login DATETIME,
    osc_total_deposit DECIMAL(15,2) DEFAULT 0,
    osc_total_withdraw DECIMAL(15,2) DEFAULT 0,
    osc_ip VARCHAR(45),
    osc_referrer VARCHAR(255),
    osc_cs_note TEXT,
    
    INDEX idx_tg_id (tg_id),
    INDEX idx_osc_id (osc_id),
    INDEX idx_tw_group_id (tw_group_id),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```
