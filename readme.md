# 🏠 Smart Home Backend API

Backend FastAPI cho hệ thống nhà thông minh với MQTT integration.

## 📁 Project Structure

```
smart-home-backend/
├── app/
│   ├── __init__.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py          # Settings & Environment variables
│   │   ├── database.py        # Database connection
│   │   └── security.py        # JWT, password hashing
│   ├── models/
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── home.py
│   │   ├── board.py
│   │   ├── device.py
│   │   └── firmware.py
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── home.py
│   │   ├── board.py
│   │   ├── device.py
│   │   └── firmware.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── deps.py            # Dependencies (auth, permissions)
│   │   └── v1/
│   │       ├── __init__.py
│   │       └── endpoints/
│   │           ├── __init__.py
│   │           ├── auth.py
│   │           ├── users.py
│   │           ├── homes.py
│   │           ├── rooms.py
│   │           ├── boards.py
│   │           ├── devices.py
│   │           └── firmwares.py
│   └── mqtt/
│       ├── __init__.py
│       ├── client.py          # MQTT client
│       └── handlers.py        # MQTT message handlers
├── board_profiles/             # Board configuration JSONs
│   ├── ESP32-4CH.json
│   └── ESP32-8CH.json
├── firmwares/                  # Uploaded firmware files
├── main.py                     # FastAPI application
├── requirements.txt
├── .env                        # Environment variables
├── .env.example
├── README.md
└── MQTT_PROTOCOL.md           # MQTT documentation
```

## 🚀 Setup & Installation

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Setup PostgreSQL Database

```bash
# Install PostgreSQL
sudo apt install postgresql postgresql-contrib

# Create database
sudo -u postgres psql
CREATE DATABASE smarthome;
CREATE USER smarthome_user WITH PASSWORD 'your_password';
GRANT ALL PRIVILEGES ON DATABASE smarthome TO smarthome_user;
\q
```

### 3. Configure Environment Variables

Copy `.env.example` to `.env` and update:

```bash
cp .env.example .env
nano .env
```

```env
# Database
DATABASE_URL=postgresql://smarthome_user:your_password@localhost:5432/smarthome

# Security
SECRET_KEY=your-super-secret-key-change-this
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# MQTT
MQTT_BROKER=localhost
MQTT_PORT=1883
MQTT_USERNAME=your_mqtt_user
MQTT_PASSWORD=your_mqtt_password
MQTT_CLIENT_ID=smarthome_backend

# CORS
CORS_ORIGINS=["http://localhost:3000"]
```

### 4. Install & Setup Mosquitto MQTT Broker

```bash
# Install Mosquitto
sudo apt install mosquitto mosquitto-clients

# Configure Mosquitto
sudo nano /etc/mosquitto/mosquitto.conf
```

Add:
```
listener 1883
allow_anonymous false
password_file /etc/mosquitto/passwd
```

Create MQTT user:
```bash
sudo mosquitto_passwd -c /etc/mosquitto/passwd your_mqtt_user
sudo systemctl restart mosquitto
```

### 5. Run Application

```bash
# Development
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Production
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
```

## 📚 API Documentation

Once running, access:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## 🔑 Authentication

### Register
```bash
curl -X POST "http://localhost:8000/api/v1/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "full_name": "John Doe",
    "password": "your_password"
  }'
```

### Login
```bash
curl -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "your_password"
  }'
```

Response:
```json
{
  "access_token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "token_type": "bearer"
}
```

### Use Token
```bash
curl -X GET "http://localhost:8000/api/v1/users/me" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

## 🏠 Basic Usage Flow

### 1. Create Home
```bash
curl -X POST "http://localhost:8000/api/v1/homes" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Nhà Hà Nội",
    "address": "123 Phố Huế"
  }'
```

### 2. Create Room
```bash
curl -X POST "http://localhost:8000/api/v1/homes/1/rooms" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Phòng khách",
    "room_type": "living_room"
  }'
```

### 3. Pair Board (after ESP32 sends pairing request)
```bash
# Get nearby boards
curl -X GET "http://localhost:8000/api/v1/boards/nearby?seconds=30" \
  -H "Authorization: Bearer YOUR_TOKEN"

# Claim board
curl -X POST "http://localhost:8000/api/v1/boards/1/claim" \
  -H "Authorization: Bearer YOUR_TOKEN"

# Pair to home
curl -X POST "http://localhost:8000/api/v1/boards/1/pair" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"home_id": 1}'
```

### 4. Control Device
```bash
curl -X POST "http://localhost:8000/api/v1/devices/1/control" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "command": "state",
    "value": "on"
  }'
```

## 🧪 Testing MQTT

### Test Pairing Request
```bash
mosquitto_pub -h localhost -p 1883 \
  -u your_mqtt_user -P your_mqtt_password \
  -t "/system/pairing/request" \
  -m '{
    "mac": "AA:BB:CC:DD:EE:FF",
    "board_type": "ESP32-4CH",
    "firmware_version": "1.0.0",
    "ip": "192.168.1.100"
  }'
```

### Subscribe to All Topics
```bash
mosquitto_sub -h localhost -p 1883 \
  -u your_mqtt_user -P your_mqtt_password \
  -t "#" -v
```

## 📊 Database Migration (Optional)

If using Alembic:

```bash
# Install Alembic
pip install alembic

# Initialize
alembic init alembic

# Create migration
alembic revision --autogenerate -m "Initial tables"

# Apply migration
alembic upgrade head
```

## 🔧 Development Tips

### Enable Debug Logging
In `main.py`:
```python
logging.basicConfig(level=logging.DEBUG)
```

### Database Shell
```bash
psql -U smarthome_user -d smarthome
```

### MQTT Monitoring
```bash
# Monitor all MQTT traffic
mosquitto_sub -h localhost -u user -P pass -t '#' -v
```

## 🐛 Troubleshooting

### Database Connection Error
- Check PostgreSQL is running: `sudo systemctl status postgresql`
- Verify DATABASE_URL in .env
- Test connection: `psql -U smarthome_user -d smarthome`

### MQTT Connection Error
- Check Mosquitto is running: `sudo systemctl status mosquitto`
- Verify MQTT credentials
- Test: `mosquitto_pub -h localhost -t test -m "hello"`

### Import Errors
- Ensure all `__init__.py` files exist
- Check Python path: `export PYTHONPATH="${PYTHONPATH}:$(pwd)"`

## 📝 TODO

- [ ] Implement board profile loading
- [ ] Auto-create devices on pairing
- [ ] WebSocket for real-time updates
- [ ] OTA firmware update via MQTT
- [ ] Scene automation
- [ ] Notifications
- [ ] Energy monitoring
- [ ] Schedule/Timer

## 📄 License

MIT License

## 👥 Contributors

Your Name - your.email@example.com
"""
"""
# MQTT Protocol Documentation

## 📡 MQTT Topics Structure

### 1. System Topics (Board Level)

#### Pairing Request
**Topic:** `/system/pairing/request`
**Direction:** ESP32 → Backend
**Payload:**
```json
{
  "mac": "AA:BB:CC:DD:EE:FF",
  "board_type": "ESP32-4CH",
  "firmware_version": "1.0.0",
  "ip": "192.168.1.100"
}
```
**Description:** ESP32 gửi khi vào pairing mode (user nhấn nút giữ 5s)

#### Board Status
**Topic:** `/system/{mac}/status`
**Direction:** ESP32 → Backend
**Payload:**
```json
{
  "uptime": 12345,
  "free_heap": 50000,
  "rssi": -65,
  "ip": "192.168.1.100"
}
```
**Description:** ESP32 gửi định kỳ (mỗi 30s) để báo còn online

#### Last Will and Testament (LWT)
**Topic:** `/system/{mac}/lwt`
**Direction:** MQTT Broker → Backend (auto)
**Payload:** `"offline"`
**Description:** Broker tự động gửi khi ESP32 mất kết nối đột ngột

#### Pairing Response (Optional)
**Topic:** `/system/{mac}/pairing/response`
**Direction:** Backend → ESP32
**Payload:**
```json
{
  "status": "success",
  "board_id": 123,
  "home_id": 1,
  "devices": [...]
}
```

---

### 2. Device Topics

#### Device Control (Command)
**Topic:** `/devices/{mac}/{capability_index}/control`
**Direction:** Backend → ESP32
**Payload:**
```json
{
  "command": "state",
  "value": "on"
}
```
**Examples:**
- Relay: `{"command": "state", "value": "on"}` or `"off"`
- Dimmer: `{"command": "brightness", "value": 75}`
- RGB: `{"command": "color", "value": "#FF5733"}`

#### Device Status (Feedback)
**Topic:** `/devices/{mac}/{capability_index}/status`
**Direction:** ESP32 → Backend
**Payload:**
```json
{
  "state": "on",
  "power": 150.5
}
```
**Description:** ESP32 gửi sau khi thực hiện lệnh hoặc khi có thay đổi

#### Device Sensor Data
**Topic:** `/devices/{mac}/{capability_index}/data`
**Direction:** ESP32 → Backend
**Payload:**
```json
{
  "temperature": 25.5,
  "humidity": 60.2
}
```
**Description:** ESP32 gửi data từ sensors (mỗi 10s hoặc khi thay đổi lớn)

---

## 🔄 Complete Pairing Flow

```
1. User nhấn nút trên ESP32 (giữ 5s)
   ↓
2. ESP32 vào Pairing Mode
   - LED nhấp nháy
   - Connect to MQTT broker
   - Set LWT: /system/{mac}/lwt → "offline"
   ↓
3. ESP32 publish:
   Topic: /system/pairing/request
   Payload: { mac, board_type, firmware_version, ip }
   ↓
4. Backend nhận message
   - Tạo Board record trong DB (is_paired=false)
   - Subscribe to /system/{mac}/status
   - Subscribe to /system/{mac}/lwt
   ↓
5. User mở App
   - Call: GET /api/v1/boards/nearby
   - Thấy board mới (created trong 30s)
   - Hiển thị: "Tìm thấy ESP32-4CH (MAC: ...EF:12)"
   ↓
6. User confirm "Đây là board của tôi"
   - Call: POST /api/v1/boards/{board_id}/claim
   - Chọn Home
   - Call: POST /api/v1/boards/{board_id}/pair
   ↓
7. Backend update DB
   - Board.is_paired = true
   - Board.home_id = selected_home_id
   - Tạo Devices từ board_profile
   ↓
8. Backend publish (optional):
   Topic: /system/{mac}/pairing/response
   Payload: { status: "success", board_id, home_id, devices: [...] }
   ↓
9. ESP32 nhận response
   - Lưu config vào EEPROM/Flash
   - Thoát Pairing Mode
   - LED sáng xanh (paired thành công)
   - Bắt đầu subscribe device topics
   ↓
10. ESP32 subscribe:
    - /devices/{mac}/0/control (relay 1)
    - /devices/{mac}/1/control (relay 2)
    - /devices/{mac}/2/control (relay 3)
    - /devices/{mac}/3/control (relay 4)
   ↓
11. ESP32 publish initial status:
    Topic: /devices/{mac}/0/status
    Payload: { "state": "off" }
    (for each device)
   ↓
12. ✅ Hoàn tất! Ready to use.
```

---

## 🎮 Device Control Flow

```
User bật relay qua App
   ↓
App call: POST /api/v1/devices/{device_id}/control
Body: { "command": "state", "value": "on" }
   ↓
Backend publish MQTT:
Topic: /devices/{mac}/0/control
Payload: { "command": "state", "value": "on" }
   ↓
ESP32 nhận message
   - Set GPIO pin HIGH
   - Update internal state
   ↓
ESP32 publish feedback:
Topic: /devices/{mac}/0/status
Payload: { "state": "on", "timestamp": 1234567890 }
   ↓
Backend nhận status
   - Update Device.status in DB
   - Update Device.last_seen
   - Create DeviceLog
   ↓
App nhận update (via WebSocket/Polling)
   - UI shows relay ON
```

---

## 📊 Sensor Data Flow

```
ESP32 đọc sensor DHT22
   ↓
Temperature: 25.5°C
Humidity: 60.2%
   ↓
ESP32 publish:
Topic: /devices/{mac}/4/data
Payload: { "temperature": 25.5, "humidity": 60.2 }
   ↓
Backend nhận data
   - Update Device.status
   - Create DeviceLog (optional)
   ↓
App hiển thị real-time data
```

---

## 🔐 QoS Levels

- **Pairing Request:** QoS 1 (at least once)
- **Device Control:** QoS 1 (đảm bảo lệnh đến ESP32)
- **Device Status:** QoS 1 (đảm bảo backend nhận)
- **Sensor Data:** QoS 0 (fire and forget, data liên tục)
- **Board Status:** QoS 0 (heartbeat)

---

## 🛡️ Security Recommendations

1. **MQTT Authentication:** Sử dụng username/password hoặc certificates
2. **TLS/SSL:** Enable MQTT over TLS (port 8883)
3. **ACL:** Giới hạn topic access per device
4. **Token:** Validate pairing_token before pairing
5. **Rate Limiting:** Limit message rate để tránh spam

---

## 📝 Board Profile Example

```json
{
  "board_type": "ESP32-4CH",
  "capabilities": [
    {
      "index": 0,
      "type": "relay",
      "name": "Relay 1",
      "gpio": 16,
      "default_state": "off"
    },
    {
      "index": 1,
      "type": "relay",
      "name": "Relay 2",
      "gpio": 17,
      "default_state": "off"
    },
    {
      "index": 2,
      "type": "relay",
      "name": "Relay 3",
      "gpio": 18,
      "default_state": "off"
    },
    {
      "index": 3,
      "type": "relay",
      "name": "Relay 4",
      "gpio": 19,
      "default_state": "off"
    },
    {
      "index": 4,
      "type": "temperature",
      "name": "Temperature",
      "gpio": 4,
      "sensor_type": "DHT22"
    },
    {
      "index": 5,
      "type": "humidity",
      "name": "Humidity",
      "gpio": 4,
      "sensor_type": "DHT22"
    }
  ]
}
```
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.core.config import settings
from app.core.database import Base, engine
from app.api.v1 import api_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events"""
    # Startup
    print("🚀 Starting Smart Home Backend...")
    Base.metadata.create_all(bind=engine)
    print("✅ Database tables created")
    print("✅ Backend started successfully")
    
    yield
    
    # Shutdown
    print("🛑 Shutting down...")
    print("✅ Shutdown complete")

app = FastAPI(
    title="Smart Home API",
    description="Backend cho hệ thống nhà thông minh",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api/v1")

@app.get("/")
def root():
    return {
        "message": "Smart Home API",
        "version": "1.0.0",
        "docs": "/docs"
    }

@app.get("/health")
def health():
    return {"status": "healthy"}