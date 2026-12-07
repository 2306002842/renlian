# 本地演示启动脚本：设置数据库密码后启动 Django
$env:DB_NAME = "simple_face"
$env:DB_USER = "root"
$env:DB_PASSWORD = "cjy060827cjy"
$env:DB_HOST = "127.0.0.1"
$env:DB_PORT = "3306"
python manage.py runserver 127.0.0.1:8000
