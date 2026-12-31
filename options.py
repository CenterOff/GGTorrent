from policy import lt, workers, MiB
from pathlib import Path
import time


NATIVE = lt.default_settings()
DIRECT = set()


def native(key, label, *bounds):
    DIRECT.add(key)
    return (key, label, NATIVE[key], *bounds)


PAGES = [
    (
        "Общие",
        "Поведение приложения и уведомления",
        [
            (
                "language",
                "Язык после перезапуска / Language",
                0,
                ["Русский", "English", "Español", "简体中文", "हिन्दी", "العربية", "Português"],
            ),
            ("remember_history", "Сохранять историю удалённых задач на этом ПК", True),
            ("notify", "Уведомлять о завершении загрузки", True),
            ("error_notify", "Уведомлять об ошибках загрузки", False),
            ("tray", "При закрытии окна оставлять клиент в трее", True),
            ("min_tray", "При сворачивании скрывать в трей", False),
            ("confirm_exit", "Спрашивать перед выходом при активных задачах", False),
            ("save_seconds", "Сохранять прогресс каждые, с", 30, 5, 600),
            ("pause_start", "При запуске ставить восстановленные задачи на паузу", False),
        ],
    ),
    (
        "Интерфейс",
        "Вид главного окна",
        [
            ("sidebar", "Показывать разделы слева", True),
            ("details", "Показывать нижнюю панель сведений", True),
            ("toolbar", "Показывать панель команд", True),
            ("zebra", "Чередовать цвет строк", True),
            ("mask", "Скрывать IP-адреса на вкладке «Пиры»", True),
            (
                "double",
                "Двойной щелчок по задаче",
                0,
                ["Выбор файлов", "Открыть папку", "Пауза или продолжить", "Свойства"],
            ),
            ("history", "График скорости, мин", 3, 1, 60),
            ("log_lines", "Строк в журнале", 500, 50, 10000),
        ],
    ),
    (
        "Папки и файлы",
        "Начальные значения для новых задач. Уже добавленные файлы останутся на месте.",
        [
            ("dest", "Папка загрузок", str(Path.home() / "Downloads")),
            ("category_default", "Категория по умолчанию", ""),
            ("new_paused", "Добавлять на паузе", False),
            ("new_seq", "Загружать последовательно", False),
            ("expand_files", "Раскрывать все папки при выборе файлов", False),
            ("reserve", "Пауза, если свободно меньше, ГиБ", 1, 0, 100000),
        ],
    ),
    (
        "Соединение",
        "При изменении сети клиент переподключится автоматически. Порт 0 выбирается автоматически.",
        [
            ("direct", "Скачивать и раздавать напрямую, без VPN", False),
            ("verify_route", "Проверять маршрут через Cloudflare (сервис увидит оба IP)", True),
            ("bind", "Локальный IPv4", ""),
            ("port", "Входящий порт", 0, 0, 65535),
            ("connections", "Соединений всего", 250, 2, 5000),
            ("per_job", "Соединений на задачу (0 — без лимита)", 0, 0, 5000),
            native("connection_speed", "Новых подключений в секунду", 1, 500),
            native("peer_connect_timeout", "Ожидание соединения, с", 3, 180),
            native("handshake_timeout", "Ожидание рукопожатия, с", 3, 180),
            native("min_reconnect_time", "До повторного подключения, с", 5, 3600),
        ],
    ),
    (
        "Скорость",
        "Процент считается от измеренной или введённой скорости канала. 0% включает ручной лимит в КиБ/с. Тихий режим заменяет обычные лимиты.",
        [
            ("share", "Учитывать трафик других программ на этом ПК", False),
            ("gaming", "Игровой режим вручную", False),
            ("game_auto", "Включать автоматически при запуске игры", False),
            ("game_profile", "Режим работы", 0, ["Адаптивно", "Приоритет игры", "Пауза торрентов"]),
            ("latency_ms", "Допустимый рост задержки, мс", 25, 5, 500),
            ("reserve_pct", "Запас канала в авто и игровом режиме, %", 10, 0, 90),
            ("line_down", "Канал ↓ Мбит/с", 0.0, 0, 17000),
            ("line_up", "Канал ↑ Мбит/с", 0.0, 0, 17000),
            ("pct_down", "Доля приёма, %", 0, 0, 100),
            ("pct_up", "Доля отдачи, %", 0, 0, 100),
            ("down", "Приём, КиБ/с (0 — без лимита)", 0, 0, 2000000),
            ("up", "Отдача, КиБ/с (0 — без лимита)", 0, 0, 2000000),
            ("alt_down", "Тихий режим · приём", 2048, 0, 2000000),
            ("alt_up", "Тихий режим · отдача", 256, 0, 2000000),
            ("per_upload", "Слотов отдачи на задачу (0 — без лимита)", 0, 0, 1000),
            native("rate_limit_ip_overhead", "Учитывать служебный трафик IP в лимитах"),
        ],
    ),
    (
        "BitTorrent",
        "Выбор транспорта действует на новые подключения. Участники раздачи видят ваш сетевой адрес.",
        [
            ("dht", "Искать участников через DHT", True),
            ("pex", "Обмениваться списками пиров (PEX)", True),
            ("transport", "Транспорт", 0, ["TCP и µTP", "Только TCP", "Только µTP"]),
            ("incoming", "Принимать входящие подключения пиров", True),
            native("max_pex_peers", "Адресов от одного пира через PEX", 1, 500),
            native("max_peerlist_size", "Адресов в списке пиров на задачу", 100, 50000),
            native("close_redundant_connections", "Закрывать ненужные соединения"),
            native(
                "seeding_outgoing_connections", "Устанавливать исходящие соединения при раздаче"
            ),
        ],
    ),
    (
        "Трекеры",
        "Дополнительные анонсы увеличивают число обращений к трекерам.",
        [
            native("prefer_udp_trackers", "Предпочитать UDP при наличии двух протоколов"),
            native("announce_to_all_tiers", "Обращаться ко всем группам трекеров"),
            native("announce_to_all_trackers", "Обращаться ко всем трекерам группы"),
            native("tracker_completion_timeout", "Общий тайм-аут запроса, с", 5, 600),
            native("tracker_receive_timeout", "Ожидание ответа, с", 2, 300),
            native("max_concurrent_http_announces", "Одновременных запросов HTTP", 1, 200),
        ],
    ),
    (
        "Очередь",
        "Внеочередные задачи обходят лимиты количества, времени и рейтинга. При значении 0 лимит времени или рейтинга отключён.",
        [
            ("stall_seconds", "Умная очередь · уступить место через, с (0 — выкл.)", 90, 0, 3600),
            ("slow_kib", "Порог медленной загрузки, КиБ/с", 32, 0, 1048576),
            ("downloads", "Одновременных загрузок", 3, 1, 999),
            ("seeds", "Одновременных раздач", 5, 1, 999),
            ("ratio", "Остановить раздачу при рейтинге", 0.0, 0, 10000),
            ("seed_minutes", "Лимит времени полной раздачи, мин", 0, 0, 5256000),
            ("recent_hours", "Раздел «Недавние», ч", 24, 1, 8760),
        ],
    ),
    (
        "Планировщик",
        "Тихий режим по местному времени. Ночной интервал относится к дню его начала. Ручной режим действует независимо от расписания.",
        [
            ("schedule", "Включить расписание", False),
            (
                "week",
                "Дни начала",
                0,
                ["Каждый день", "Понедельник — пятница", "Суббота и воскресенье", "Выбрать дни"],
            ),
            *[
                (f"day{i}", day, True)
                for i, day in enumerate(
                    [
                        "Понедельник",
                        "Вторник",
                        "Среда",
                        "Четверг",
                        "Пятница",
                        "Суббота",
                        "Воскресенье",
                    ]
                )
            ],
            ("start", "С какого часа включительно", 9, 0, 23),
            ("end", "До какого часа", 18, 0, 23),
        ],
    ),
    (
        "Диск",
        "Количество потоков влияет на загрузку процессора и диска. При автоматической настройке очередь записи меняется от 1 до 16 МиБ.",
        [
            ("hash_threads", "Потоков проверки", workers, 1, 32),
            native("aio_threads", "Потоков дисковых операций", 1, 64),
            native("file_pool_size", "Открытых файлов в пуле", 5, 2048),
            ("adaptive", "Автоматически менять очередь записи", True),
            ("write_mb", "Фиксированная очередь записи, МиБ", 4, 1, 256),
        ],
    ),
    (
        "Дополнительно",
        "Параметры запросов к пирам. При нестабильной работе верните значения этой страницы по умолчанию.",
        [
            native("request_queue_time", "Запас запросов, с", 1, 30),
            native("max_out_request_queue", "Исходящих запросов на пира", 10, 5000),
            native("max_allowed_in_request_queue", "Входящих запросов на пира", 10, 5000),
            native("piece_timeout", "Ожидание блока, с", 3, 300),
            native("request_timeout", "Ожидание запроса, с", 5, 600),
            native("peer_timeout", "Тайм-аут пира, с", 10, 1800),
            native("strict_end_game_mode", "Строгий режим завершения загрузки"),
            native("use_parole_mode", "Перепроверять пиры после повреждения данных"),
        ],
    ),
]
FIELDS = {f[0]: f for _, _, rows in PAGES for f in rows}
DEFAULT = {k: f[2] for k, f in FIELDS.items()} | dict(alt=False, jobs={})


def speed(cfg, hour, weekday=None):
    a, b = cfg["start"], cfg["end"]
    weekday = time.localtime().tm_wday if weekday is None else weekday
    if a > b and hour < b:
        weekday = (weekday - 1) % 7
    day = [True, weekday < 5, weekday >= 5, cfg.get(f"day{weekday}", True)][cfg.get("week", 0)]
    active = cfg["alt"] or (
        cfg["schedule"] and day and (a <= hour < b if a < b else hour >= a or hour < b)
    )
    prefix = "alt_" if active else ""
    rates = {}
    for k in ("down", "up"):
        pct = cfg.get("pct_" + k, 0)
        if not active and pct:
            value = max(1, int(cfg["line_" + k] * 125000 * pct / 100))
        else:
            value = cfg[prefix + k] * 1024
        rates[k + "load_rate_limit"] = value
    return active, rates


def runtime(c):
    tcp = c["transport"] != 2
    utp = c["transport"] != 1
    return {k: c[k] for k in DIRECT} | dict(
        enable_dht=c["dht"],
        connections_limit=c["connections"],
        enable_outgoing_tcp=tcp,
        enable_outgoing_utp=utp,
        enable_incoming_tcp=tcp and c["incoming"],
        enable_incoming_utp=utp and c["incoming"],
        hashing_threads=c["hash_threads"],
        checking_mem_usage=256 * c["hash_threads"],
    )


def validate(c):
    if any(type(c[k]) is not bool for k in ("direct", "verify_route")):
        raise ValueError("Некорректный режим подключения")
    for k, f in FIELDS.items():
        v = c[k]
        if len(f) == 5 and not f[3] <= v <= f[4]:
            raise ValueError(f"Проверьте значение «{f[1]}»")
        if len(f) == 4 and not 0 <= v < len(f[3]):
            raise ValueError(f"Проверьте значение «{f[1]}»")
    for k in ("down", "up"):
        if (
            c["share"]
            or ((c["gaming"] or c["game_auto"]) and c["game_profile"] != 2)
            or c["pct_" + k]
        ) and c["line_" + k] <= 0:
            raise ValueError("Измерьте канал или укажите скорость в Мбит/с для обоих направлений.")
    if c["schedule"] and c["start"] == c["end"]:
        raise ValueError("Начало и конец расписания должны отличаться")
    if c["schedule"] and c["week"] == 3 and not any(c[f"day{i}"] for i in range(7)):
        raise ValueError("Выберите хотя бы один день")
    if c["tracker_receive_timeout"] > c["tracker_completion_timeout"]:
        raise ValueError("Время ожидания ответа трекера превышает общий тайм-аут")
    if c["piece_timeout"] > c["request_timeout"] or c["request_timeout"] > c["peer_timeout"]:
        raise ValueError("Тайм-ауты должны идти по возрастанию от блока к запросу и пиру")
