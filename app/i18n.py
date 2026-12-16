from __future__ import annotations

_LANG = "en"

_STRINGS: dict[str, tuple[str, str]] = {
    # ---------------------------------------------------------------- app / shell
    "app.title": (
        "PLC Logger — Scheduled PLC Data Collection",
        "PLC Logger — جمع‌آوری زمان‌بندی‌شده داده PLC",
    ),
    "app.subtitle": (
        "Scheduled data collection from Siemens PLCs (OPC UA / Direct S7) into Excel",
        "جمع‌آوری زمان‌بندی‌شده داده از PLC های زیمنس (OPC UA / S7 مستقیم) و ثبت در اکسل",
    ),
    "app.settings": ("Settings", "تنظیمات"),
    "app.help": ("Guide", "راهنما"),
    "app.about": ("About", "درباره"),
    "app.add_plc": ("Add PLC", "افزودن PLC"),
    "app.ready": ("Ready", "آماده"),
    "app.show_window": ("Show window", "نمایش پنجره"),
    "app.quit": ("Quit", "خروج"),
    "app.start_all": ("Start all", "شروع همه"),
    "app.stop_all": ("Stop all", "توقف همه"),
    "engine.busy": (
        "Logging is already running in another instance{owner}. Close it or stop the service before starting the engine here.",
        "ثبت داده در نمونهٔ دیگری{owner} در حال اجراست. پیش از شروع موتور در اینجا، آن را ببندید یا سرویس را متوقف کنید.",
    ),
    "engine.owner_service": (" (Windows service)", " (سرویس ویندوز)"),
    "engine.owner_app": (" (another PLC Logger window)", " (پنجرهٔ دیگری از PLC Logger)"),
    "app.quit_pipe_failed": (
        "Could not open the control pipe; external --quit/--show commands may not reach this window.",
        "باز کردن کانال کنترل ناموفق بود؛ ممکن است فرمان‌های --quit/--show از نمونه‌های دیگر به این پنجره نرسد.",
    ),
    # ---------------------------------------------------------------------- stats
    "stats.total": ("PLCs", "تعداد PLC"),
    "stats.connected": ("Connected", "متصل"),
    "stats.errors": ("In error", "در خطا / قطع"),
    "stats.samples": ("Samples today", "نمونه‌های امروز"),
    # ---------------------------------------------------------------------- table
    "table.plcs": ("PLCs", "PLC ها"),
    "table.name": ("PLC name", "نام PLC"),
    "table.conn": ("Connection", "نوع ارتباط"),
    "table.address": ("Address", "آدرس"),
    "table.interval": ("Schedule", "زمان‌بندی"),
    "table.status": ("Status", "وضعیت"),
    "table.last": ("Last sample", "آخرین نمونه"),
    "table.errors": ("Errors", "خطاها"),
    "table.tags": ("Tags", "تگ‌ها"),
    # -------------------------------------------------------------------- buttons
    "btn.edit": ("Edit", "ویرایش"),
    "btn.tags": ("Tags", "تگ‌ها"),
    "btn.start": ("Start", "شروع"),
    "btn.stop": ("Stop", "توقف"),
    "btn.delete": ("Delete", "حذف"),
    "btn.read_now": ("Read now", "خواندن فوری"),
    "btn.open_folder": ("Open folder", "باز کردن پوشه"),
    "btn.clear_errors": ("Clear errors", "پاک کردن خطاها"),
    "btn.ok": ("OK", "تأیید"),
    "btn.save": ("Save", "ذخیره"),
    "btn.cancel": ("Cancel", "انصراف"),
    "btn.close": ("Close", "بستن"),
    "btn.refresh": ("Refresh", "به‌روزرسانی"),
    "btn.export": ("Export Excel", "خروجی اکسل"),
    "btn.browse": ("Browse…", "انتخاب…"),
    "btn.open": ("Open", "باز کردن"),
    # --------------------------------------------------------------------- states
    "state.connected": ("● Connected", "● متصل"),
    "state.connecting": ("● Connecting…", "● در حال اتصال…"),
    "state.error": ("● Error / Disconnected", "● خطا / قطع"),
    "state.stopped": ("○ Stopped", "○ متوقف"),
    "state.connected_detail": ("Connected", "اتصال برقرار است"),
    "state.connecting_detail": ("Connecting…", "در حال اتصال…"),
    "state.sim_active": ("Simulator running", "شبیه‌ساز فعال"),
    "state.waiting": ("Next sample: {when}", "نمونه بعدی: {when}"),
    "state.conn_fail": ("Connection failed: {exc}", "عدم اتصال: {exc}"),
    "state.read_error": ("Read error: {exc}", "خطای خواندن: {exc}"),
    "state.trigger_wait": (
        "Connected — waiting for trigger",
        "متصل — در انتظار تریگر",
    ),
    # ------------------------------------------------------------------- log text
    "log.start": (
        "Starting data collection for “{name}”",
        "شروع جمع‌آوری داده برای «{name}»",
    ),
    "log.stopped": (
        "Data collection for “{name}” stopped",
        "جمع‌آوری داده «{name}» متوقف شد",
    ),
    "log.unexpected": ("Unexpected error: {exc}", "خطای غیرمنتظره: {exc}"),
    "log.sim_started": ("Simulator started", "شبیه‌ساز راه‌اندازی شد"),
    "log.s7_connected": (
        "S7 connection established ({host})",
        "اتصال S7 برقرار شد ({host})",
    ),
    "log.opcua_connected": (
        "OPC UA connection established ({url})",
        "اتصال OPC UA برقرار شد ({url})",
    ),
    "log.s7_failed": (
        "S7 connection failed (attempt {n}): {exc}",
        "اتصال S7 ناموفق (تلاش {n}): {exc}",
    ),
    "log.opcua_failed": (
        "OPC UA connection failed (attempt {n}): {exc}",
        "اتصال OPC UA ناموفق (تلاش {n}): {exc}",
    ),
    "log.s7_read_failed": (
        "S7 read/disconnect error: {exc}",
        "قطع/خطای خواندن S7: {exc}",
    ),
    "log.modbus_connected": (
        "Modbus TCP connection established ({host}:{port})",
        "اتصال Modbus TCP برقرار شد ({host}:{port})",
    ),
    "log.modbus_failed": (
        "Modbus TCP connection failed (attempt {n}): {exc}",
        "اتصال Modbus TCP ناموفق (تلاش {n}): {exc}",
    ),
    "log.modbus_read_failed": (
        "Modbus read/disconnect error: {exc}",
        "قطع/خطای خواندن Modbus: {exc}",
    ),
    "log.opcua_read_failed": (
        "OPC UA read/disconnect error: {exc}",
        "قطع/خطای خواندن OPC UA: {exc}",
    ),
    "log.tag_failed": (
        "Failed to read tag “{name}” ({addr}): {exc}",
        "خطای خواندن تگ «{name}» ({addr}): {exc}",
    ),
    "log.all_tags_failed": (
        "All tag reads failed",
        "خواندن همه تگ‌ها ناموفق بود",
    ),
    "log.trigger_failed": (
        "Failed to read trigger “{name}” ({addr}): {exc}",
        "خطای خواندن تریگر «{name}» ({addr}): {exc}",
    ),
    "log.all_triggers_failed": (
        "All trigger reads failed",
        "خواندن همه تریگرها ناموفق بود",
    ),
    "log.gap_closed": (
        "Connection restored; a {s} s gap was marked in Excel",
        "اتصال برقرار شد؛ گپ {s} ثانیه‌ای در اکسل علامت‌گذاری شد",
    ),
    "log.storage_failed": ("Excel storage error: {exc}", "خطای ذخیره در اکسل: {exc}"),
    "log.workers_stuck": (
        "Workers did not stop in time: {names}",
        "کارگرها در زمان مقرر متوقف نشدند: {names}",
    ),
    "log.new_plc": ("PLC created", "PLC جدید تعریف شد"),
    "log.edit_plc": ("PLC settings updated", "تنظیمات PLC ویرایش شد"),
    "log.del_plc": ("PLC deleted", "PLC حذف شد"),
    "log.clear_errors": (
        "PLC error count cleared (was {count})",
        "شمارنده خطای PLC پاک شد (قبلاً {count})",
    ),
    "log.settings_saved": ("App settings updated", "تنظیمات برنامه به‌روزرسانی شد"),
    "log.app_started": ("Application started", "برنامه اجرا شد"),
    "log.app_closed": ("Application closed", "برنامه بسته شد"),
    "log.app_closed_reason": (
        "Application closed — reason: {reason}",
        "برنامه بسته شد — علت: {reason}",
    ),
    "log.manual_requested": ("Manual sample requested", "درخواست نمونه‌برداری فوری"),
    "log.stopping": ("Stopping…", "در حال توقف…"),
    # --------------------------------------------------------------- status bar
    "status.plc_added": ("PLC “{name}” added.", "PLC «{name}» اضافه شد."),
    "status.plc_updated": ("PLC “{name}” updated.", "PLC «{name}» به‌روزرسانی شد."),
    "status.plc_deleted": ("PLC “{name}” deleted.", "PLC «{name}» حذف شد."),
    "status.errors_cleared": (
        "Error count for “{name}” cleared.",
        "شمارنده خطای «{name}» پاک شد.",
    ),
    "status.settings_saved": ("Settings saved.", "تنظیمات ذخیره شد."),
    "status.language_reloaded": (
        "Language changed; window reloaded.",
        "زبان تغییر کرد؛ پنجره مجدداً بارگذاری شد.",
    ),
    # ----------------------------------------------------------------- tabs
    "tab.log": ("Live log", "لاگ زنده"),
    "tab.history": ("Reports & communication history", "گزارش و تاریخچه ارتباطات"),
    # ------------------------------------------------------------ PLC dialog
    "plc.new_title": ("New PLC", "تعریف PLC جدید"),
    "plc.edit_title": ("Edit PLC — {name}", "ویرایش PLC — {name}"),
    "plc.name": ("PLC name:", "نام PLC:"),
    "plc.name_ph": ("Unique name, e.g. Line 1 PLC", "نام یکتا، مثلاً PLC خط تولید ۱"),
    "plc.conn_type": ("Connection type:", "نوع ارتباط:"),
    "plc.enabled": (
        "Enabled (auto-start with the app)",
        "فعال (شروع خودکار با اجرای برنامه)",
    ),
    "plc.notify": ("Notify on connection loss", "اعلان هنگام قطع ارتباط"),
    "tab.conn": ("Connection & schedule", "اتصال و زمان‌بندی"),
    "tab.tags": ("Tags (data addresses)", "تگ‌ها (آدرس داده)"),
    "tab.triggers": ("Trigger condition", "شرط تریگر"),
    "tab.storage": ("Excel storage", "ذخیره‌سازی اکسل"),
    # -------------------------------------------------------------- schedule
    "sched.label": ("Sampling interval:", "بازه نمونه‌برداری:"),
    "sched.group": ("Schedule & retry", "زمان‌بندی و تلاش مجدد"),
    "sched.every": ("Every:", "هر:"),
    "sched.seconds": ("Seconds", "ثانیه"),
    "sched.minutes": ("Minutes", "دقیقه"),
    "sched.hours": ("Hours", "ساعت"),
    "sched.days": ("Days", "روز"),
    "sched.monthly": ("Monthly (specific day)", "ماهانه (روز مشخص)"),
    "sched.day": ("Day of month:", "روز ماه:"),
    "sched.time": ("Time:", "ساعت:"),
    "sched.note": (
        "Monthly mode samples once a month on the chosen day of the calendar "
        "selected in Settings. If the month is shorter, its last day is used. "
        "Times are Tehran time.",
        "حالت ماهانه یک بار در ماه، در روز انتخاب‌شده از تقویمِ تنظیمات نمونه می‌گیرد. "
        "اگر ماه کوتاه‌تر باشد، آخرین روز ماه استفاده می‌شود. ساعت‌ها به وقت تهران است.",
    ),
    "sched.every_s": ("Every {v} s", "هر {v} ثانیه"),
    "sched.every_min": ("Every {v} min", "هر {v} دقیقه"),
    "sched.every_h": ("Every {v} h", "هر {v} ساعت"),
    "sched.every_d": ("Every {v} d", "هر {v} روز"),
    "sched.monthly_desc": ("Monthly · day {d} at {time}", "ماهانه · روز {d} ساعت {time}"),
    "suffix.s": (" s", " ثانیه"),
    "suffix.min": (" min", " دقیقه"),
    "suffix.h": (" h", " ساعت"),
    "suffix.d": (" d", " روز"),
    "timeout.label": ("Connection timeout:", "تایم‌اوت اتصال:"),
    "retry.label": ("Retry interval:", "فاصله تلاش مجدد:"),
    # ---------------------------------------------------------------- protocol
    "opcua.url": ("Endpoint URL:", "آدرس Endpoint:"),
    "opcua.security": ("Security policy:", "سیاست امنیتی:"),
    "opcua.user": ("Username:", "نام کاربری:"),
    "opcua.pass": ("Password:", "رمز عبور:"),
    "opcua.hint": (
        "For Basic256Sha256 a client certificate is generated automatically in\n"
        "{certs} and must be trusted in the PLC.",
        "برای اتصال امن (Basic256Sha256) گواهی کلاینت خودکار در مسیر\n"
        "{certs} ساخته می‌شود و باید در PLC نیز Trust شود.",
    ),
    "s7.model": ("PLC model:", "مدل PLC:"),
    "s7.host": ("IP address:", "آدرس IP:"),
    "s7.rack": ("Rack:", "Rack:"),
    "s7.slot": ("Slot:", "Slot:"),
    "s7.port": ("Port:", "پورت:"),
    "s7.hint": (
        "Defaults: S7-1200 → Rack=0, Slot=1; S7-300 → Rack=0, Slot=2.\n"
        "PUT/GET access must be enabled in the PLC. Tags use DB1.DBD0 / M10.0 format.",
        "پیش‌فرض: S7-1200 → Rack=0، Slot=1 و S7-300 → Rack=0، Slot=2.\n"
        "در PLC باید دسترسی PUT/GET فعال باشد و آدرس‌ها به‌صورت DB1.DBD0 / M10.0 وارد شوند.",
    ),
    "sim.hint": (
        "Simulator mode works without real hardware for testing.\n"
        "Values are generated per tag data type.",
        "حالت شبیه‌ساز بدون نیاز به PLC واقعی برای تست برنامه استفاده می‌شود.\n"
        "مقادیر بر اساس «نوع داده» هر تگ به‌صورت تصادفی/موج تولید می‌شوند.",
    ),
    "modbus.host": ("IP address:", "آدرس IP:"),
    "modbus.port": ("Port:", "پورت:"),
    "modbus.unit": ("Unit / Slave ID:", "شناسه واحد / اسلیو:"),
    "modbus.order": ("32-bit byte order:", "ترتیب بایت ۳۲ بیتی:"),
    "modbus.order_abcd": ("ABCD (big-endian)", "ABCD (بزرگ‌ترین بایت اول)"),
    "modbus.order_badc": ("BADC (byte-swapped)", "BADC (تعویض بایت)"),
    "modbus.order_cdab": ("CDAB (word-swapped)", "CDAB (تعویض ورد)"),
    "modbus.order_dcba": ("DCBA (little-endian)", "DCBA (کوچک‌ترین بایت اول)"),
    "modbus.hint": (
        "Areas: HR = holding registers, IR = input registers, C = coils, DI = discrete inputs.\n"
        "Address examples: HR:0, IR:10, C:5, DI:3 — or classic 40001, 30001, 10001, 00001. "
        "Use a bit suffix for bits inside a register (e.g. HR:10.3 with type Bool).",
        "نواحی: HR رجیستر نگهدارنده، IR رجیستر ورودی، C کویل و DI ورودی دیجیتال است.\n"
        "نمونه آدرس: HR:0، IR:10، C:5، DI:3 — یا آدرس کلاسیک 40001، 30001، 10001، 00001.\n"
        "برای بیت داخل رجیستر از پسوند بیت استفاده کنید (مثلاً HR:10.3 با نوع Bool).",
    ),
    "modbus.endpoint": (
        "{host}:{port} · unit {unit}",
        "{host}:{port} · واحد {unit}",
    ),
    # -------------------------------------------------------------------- tags
    "tags.name": ("Name", "نام تگ"),
    "tags.address": ("Address", "آدرس"),
    "tags.dtype": ("Type", "نوع داده"),
    "tags.unit": ("Unit", "واحد"),
    "tags.scale": ("Scale / Offset", "مقیاس / آفست"),
    "tags.deadband": ("Deadband", "باند مرده"),
    "tags.add": ("Add tag", "افزودن تگ"),
    "tags.edit": ("Edit", "ویرایش"),
    "tags.del": ("Delete", "حذف"),
    "tags.hint": (
        "OPC UA: use the NodeId (e.g. ns=3;s=\"DB1\".Temp). "
        "Direct S7: DB1.DBD0, DB1.DBX0.0, MW20 or I0.0. "
        "Modbus TCP: HR:0, IR:10, C:5, DI:3 (or 40001 / 30001 / 10001 / 00001).",
        "OPC UA: آدرس همان NodeId است (مثل ns=3;s=\"DB1\".Temp). "
        "S7 مستقیم: آدرس مانند DB1.DBD0، DB1.DBX0.0، MW20 یا I0.0. "
        "Modbus TCP: آدرس مانند HR:0، IR:10، C:5، DI:3 (یا 40001 / 30001 / 10001 / 00001).",
    ),
    "tag.new_title": ("Add tag", "افزودن تگ"),
    "tag.edit_title": ("Edit tag", "ویرایش تگ"),
    "tag.name": ("Name:", "نام تگ:"),
    "tag.name_ph": ("e.g. Temperature", "مثلاً دما"),
    "tag.address": ("Address:", "آدرس:"),
    "tag.address_ph": (
        'e.g. DB1.DBD0, HR:0 or ns=3;s="DB1".Temp',
        'مثلاً DB1.DBD0 یا HR:0 یا ns=3;s="DB1".Temp',
    ),
    "tag.dtype": ("Data type:", "نوع داده:"),
    "tag.length": ("String length (chars):", "طول رشته (کاراکتر):"),
    "tag.scale": ("Scale (×):", "ضریب مقیاس (×):"),
    "tag.offset": ("Offset (+):", "آفست (+):"),
    "tag.unit": ("Unit:", "واحد مهندسی:"),
    "tag.unit_ph": ("e.g. °C", "مثلاً °C"),
    "tag.deadband": ("Deadband (±):", "باند مرده (±):"),
    "tag.hint": (
        "Stored value = raw × scale + offset (numeric tags only). "
        "Deadband: 0 writes every scheduled sample; a positive value writes only when "
        "the value changes by at least this amount (engineering units; use 1 for Bool). "
        "A sample is written when any tag exceeds its deadband. Trigger bits take "
        "precedence and ignore deadband. "
        "String tags: OPC UA reads any text node; S7 uses a byte address such as "
        "DB1.DBB10 and reads a Siemens String (length = max chars); Modbus reads "
        "ceil(length/2) registers as UTF-8 text. For strings, a positive deadband "
        "writes only when the text changes.",
        "مقدار ثبت‌شده = مقدار خام × ضریب + آفست (فقط تگ‌های عددی). "
        "باند مرده: مقدار ۰ یعنی ثبت در هر نمونه زمان‌بندی‌شده؛ مقدار مثبت فقط وقتی ثبت "
        "می‌کند که تغییر مقدار دست‌کم به این اندازه باشد (در واحد مهندسی؛ برای بولی ۱). "
        "اگر هر تگی از باند مرده خود عبور کند، یک نمونه ثبت می‌شود. تریگرها بر باند مرده "
        "مقدم‌اند و آن را نادیده می‌گیرند. "
        "تگ String: در OPC UA هر گرهٔ متنی خوانده می‌شود؛ در S7 از آدرس بایتی مثل "
        "DB1.DBB10 به‌صورت Siemens String خوانده می‌شود (طول = حداکثر کاراکتر)؛ در Modbus "
        "به اندازهٔ ceil(طول/۲) رجیستر به‌صورت متن UTF-8 خوانده می‌شود. برای رشته، "
        "باند مردهٔ مثبت یعنی ثبت فقط هنگام تغییر متن.",
    ),
    "tag.err_name": ("Enter a tag name.", "نام تگ را وارد کنید."),
    "tag.err_dup": ("Tag name is duplicated.", "نام تگ تکراری است."),
    # ---------------------------------------------------------------- triggers
    "trigger.mode": ("Logic:", "منطق:"),
    "trigger.mode_any": (
        "Any trigger — record on each rising edge",
        "هر تریگر — ثبت با هر لبه بالا رونده",
    ),
    "trigger.mode_all": (
        "All triggers — record when all are high",
        "همه تریگرها — ثبت وقتی همه بالا هستند",
    ),
    "trigger.mode_on_any": (
        "One bit ON — record while any selected bit is high",
        "یک بیت روشن — تا وقتی هر بیت انتخاب‌شده بالا است",
    ),
    "trigger.mode_on_all": (
        "Several bits ON — record while all selected bits are high",
        "چند بیت روشن — تا وقتی همهٔ بیت‌های انتخاب‌شده بالا هستند",
    ),
    "trigger.add": ("Add trigger bit", "افزودن بیت تریگر"),
    "trigger.edit": ("Edit", "ویرایش"),
    "trigger.del": ("Delete", "حذف"),
    "trigger.new_title": ("Add trigger bit", "افزودن بیت تریگر"),
    "trigger.edit_title": ("Edit trigger bit", "ویرایش بیت تریگر"),
    "trigger.name": ("Name:", "نام:"),
    "trigger.address": ("Bit address:", "آدرس بیت:"),
    "trigger.last_on": ("Last activation", "آخرین فعال‌سازی"),
    "trigger.name_ph": ("e.g. Start pulse", "مثلاً پالس شروع"),
    "trigger.address_ph": (
        "e.g. DB1.DBX0.0, M10.0 or C:5",
        "مثلاً DB1.DBX0.0، M10.0 یا C:5",
    ),
    "trigger.err_name": ("Enter a trigger name.", "نام تریگر را وارد کنید."),
    "trigger.err_addr": ("Enter a bit address.", "آدرس بیت را وارد کنید."),
    "trigger.err_dup": ("Trigger name is duplicated.", "نام تریگر تکراری است."),
    "trigger.addr_hint": (
        "Bit address examples: DB1.DBX0.0 or M10.0 (S7), C:5 / DI:3 / HR:0.3 "
        "(Modbus), OPC UA NodeId. Edge modes write on a 0 → 1 edge; ON modes "
        "write every sample while the bits stay high.",
        "نمونه آدرس بیت: DB1.DBX0.0 یا M10.0 (S7)، C:5 / DI:3 / HR:0.3 (Modbus) "
        "یا NodeId در OPC UA. حالت‌های لبه با لبه ۰ → ۱ می‌نویسند؛ حالت‌های روشن "
        "تا وقتی بیت‌ها بالا هستند در هر نمونه می‌نویسند.",
    ),
    "trigger.hint": (
        "The PLC is read on the schedule, but a row is written only when the trigger "
        "condition holds. “Any trigger” / “All triggers” write once on a rising edge "
        "(0 → 1); the first read after connecting only initializes the state. “One bit "
        "ON” writes on every sample while at least one selected bit is high; “Several "
        "bits ON” writes while all selected bits are high. For edge modes choose a "
        "schedule interval shorter than the pulse width. Empty list = record every "
        "sample. The “Last activation” column shows the latest time each bit went "
        "high (0 → 1 or was first seen high after connecting), saved across restarts.",
        "PLC طبق زمان‌بندی خوانده می‌شود، اما سطر فقط وقتی نوشته می‌شود که شرط تریگر "
        "برقرار باشد. «هر تریگر» و «همه تریگرها» فقط یک‌بار با لبه بالا رونده (۰ → ۱) "
        "می‌نویسند؛ اولین خواندن پس از اتصال فقط وضعیت را مقداردهی می‌کند. «یک بیت روشن» "
        "تا وقتی دست‌کم یک بیت انتخاب‌شده بالا است، و «چند بیت روشن» تا وقتی همه بیت‌ها "
        "بالا هستند، در هر نمونه می‌نویسد. برای حالت‌های لبه، بازه زمان‌بندی را کوتاه‌تر "
        "از مدت پالس انتخاب کنید. فهرست خالی = ثبت همه نمونه‌ها. ستون «آخرین فعال‌سازی» "
        "آخرین زمانی را نشان می‌دهد که هر بیت بالا رفته (۰ → ۱ یا اولین مشاهدهٔ بالا پس "
        "از اتصال) و پس از راه‌اندازی مجدد هم ذخیره می‌ماند.",
    ),
    # ----------------------------------------------------------------- storage
    "storage.mode": ("Storage mode:", "حالت ذخیره:"),
    "storage.monthly": ("Monthly file (daily sheets)", "فایل ماهانه (شیت روزانه)"),
    "storage.daily": ("Daily file", "فایل روزانه"),
    "storage.single": ("Single rotating file", "فایل تجمعی با چرخش"),
    "storage.max_rows": ("Max rows per sheet:", "حداکثر سطر در هر شیت:"),
    "storage.max_size": ("Max file size:", "حداکثر حجم هر فایل:"),
    "storage.folder": ("Storage folder (optional):", "پوشه ذخیره (اختیاری):"),
    "storage.folder_ph": ("Empty = default app folder", "خالی = مسیر پیش‌فرض برنامه"),
    "storage.ms": ("Record milliseconds in time column", "ثبت میلی‌ثانیه در ستون ساعت"),
    "storage.unlimited": ("No limit", "بدون محدودیت"),
    "storage.pattern": ("File name pattern (optional):", "الگوی نام فایل (اختیاری):"),
    "storage.pattern_ph": (
        "{name}_{date}  ·  tokens: {name} {year} {month} {day} {ym} {date}",
        "{name}_{date}  ·  کلمات: {name} {year} {month} {day} {ym} {date}",
    ),
    "storage.pattern_hint": (
        "Example: Line1_{date} → Line1_1405-09-18.xlsx. Leave empty for the default name.",
        "نمونه: Line1_{date} ← فایل Line1_1405-09-18.xlsx. برای نام پیش‌فرض خالی بگذارید.",
    ),
    "gsheet.group": ("Google Sheets", "گوگل شیت"),
    "gsheet.url": ("Web app URL:", "آدرس Web App:"),
    "gsheet.token": ("Shared token:", "توکن مشترک:"),
    "gsheet.max_rows": ("Max rows per sheet file:", "حداکثر سطر در هر فایل شیت:"),
    "gsheet.max_rows_hint": (
        "When a new day's tab starts and the current Google Sheet already holds "
        "this many data rows, a new file (name_p2, name_p3, …) is created "
        "automatically. 0 = no limit.",
        "وقتی شیت یک روز جدید شروع شود و فایل گوگل‌شیت فعلی این تعداد سطر داده "
        "داشته باشد، فایل جدید (name_p2، name_p3، …) خودکار ساخته می‌شود. "
        "۰ = بدون محدودیت.",
    ),
    "gsheet.url_ph": (
        "https://script.google.com/macros/s/.../exec",
        "https://script.google.com/macros/s/.../exec",
    ),
    "gsheet.hint": (
        "Mirror every saved row into Google Sheets. Deploy the web app exactly as "
        "described in Help (access: Anyone) and paste its /exec URL and the same "
        "secret here, then press Test connection. Leave empty to disable. Rows are "
        "queued on disk if Google is unreachable and retried automatically.",
        "هر سطر ذخیره‌شده را در گوگل شیت هم ثبت می‌کند. Web App را دقیقاً طبق راهنمای "
        "برنامه بسازید (دسترسی: Anyone) و آدرس /exec و همان رمز را اینجا وارد کنید، سپس "
        "«آزمایش اتصال» را بزنید. خالی = غیرفعال. اگر گوگل در دسترس نباشد، سطرها روی "
        "دیسک صف می‌شوند و خودکار دوباره ارسال می‌گردند.",
    ),
    "gsheet.test": ("Test connection", "آزمایش اتصال"),
    "gsheet.testing": ("Testing…", "در حال آزمایش…"),
    "gsheet.test_ok": (
        "Connection OK — the web app accepted the token and reached the spreadsheet.",
        "اتصال برقرار است — Web App توکن را پذیرفت و به فایل شیت دسترسی داشت.",
    ),
    "gsheet.test_fail": ("Connection failed: {exc}", "اتصال ناموفق بود: {exc}"),
    "gsheet.test_old": (
        "Connected, but the deployed receiver script is older than 1.2.0. "
        "Replace the Apps Script code and deploy a new version "
        "(Deploy → Manage deployments → Edit → Version: New version) to enable "
        "reconnect sync, file rotation and deleted-file detection.",
        "اتصال برقرار است، اما نسخهٔ Deployشدهٔ گیرنده قدیمی‌تر از ۱.۲.۰ است. کد "
        "Apps Script را جایگزین و نسخهٔ جدید را Deploy کنید "
        "(Deploy → Manage deployments → Edit → Version: New version) تا سینک پس از "
        "قطعی، چرخش فایل و تشخیص فایل حذف‌شده فعال شود.",
    ),
    "gsheet.test_no_url": (
        "Enter the web app /exec URL first.",
        "ابتدا آدرس /exec مربوط به Web App را وارد کنید.",
    ),
    "gsheet.err_url": (
        "Use the https /exec URL from Deploy → Manage deployments.",
        "از آدرس https و /exec بخش Deploy → Manage deployments استفاده کنید.",
    ),
    "gsheet.err_dev": (
        "This is a /dev test link that requires a Google sign-in. Copy the /exec URL instead.",
        "این لینک آزمایشی /dev است و ورود با حساب گوگل می‌خواهد. به‌جای آن آدرس /exec را کپی کنید.",
    ),
    "gsheet.err_login": (
        "Google returned a sign-in page. Deploy the web app with access set to “Anyone”.",
        "گوگل صفحهٔ ورود برگرداند. Web App را با دسترسی «Anyone» منتشر کنید.",
    ),
    "gsheet.err_http": (
        "The web app returned HTTP {code}.",
        "Web App پاسخ HTTP {code} داد.",
    ),
    "gsheet.err_forbidden": (
        "The web app rejected the token. The token in the app must equal SECRET in the script.",
        "Web App توکن را رد کرد. توکن برنامه باید با مقدار SECRET در اسکریپت یکسان باشد.",
    ),
    "gsheet.err_body": (
        "Unexpected web app response: {body}",
        "پاسخ نامنتظرهٔ Web App: {body}",
    ),
    "gsheet.failed": (
        "Google Sheets sync failed: {exc}",
        "همگام‌سازی با گوگل شیت ناموفق بود: {exc}",
    ),
    "gsheet.recovered": (
        "Google Sheets sync recovered",
        "همگام‌سازی با گوگل شیت دوباره برقرار شد",
    ),
    "gsheet.created": (
        "Created Google Sheet “{name}”: {url}",
        "فایل گوگل شیت «{name}» ساخته شد: {url}",
    ),
    "gsheet.synced": (
        "Reconciled {n} sheet(s) with the local Excel file after reconnect",
        "پس از برقراری اتصال، {n} شیت با فایل اکسل محلی کامل همگام شد",
    ),
    "gsheet.sync_old": (
        "Full reconnect sync needs the updated receiver script. Replace the Apps Script code and deploy a new version.",
        "همگام‌سازی کامل پس از قطعی اتصال نیاز به اسکریپت جدید گیرنده دارد. کد Apps Script را جایگزین و نسخهٔ جدید را Deploy کنید.",
    ),
    "gsheet.outbox_saved": (
        "Google Sheets is unreachable; {n} row(s) queued on disk and will be retried",
        "گوگل شیت در دسترس نیست؛ {n} سطر روی دیسک در صف قرار گرفت و بعداً ارسال می‌شود",
    ),
    "gsheet.outbox_sent": (
        "Queued Google Sheets rows were sent after reconnect",
        "سطرهای در صف‌مانده پس از برقراری اتصال به گوگل شیت ارسال شدند",
    ),
    "gsheet.outbox_trimmed": (
        "Google Sheets outbox exceeded {mb} MB; oldest {n} queued batch(es) dropped",
        "صف دیسکی گوگل شیت از {mb} مگابایت گذشت؛ {n} دسته قدیمی‌تر حذف شد",
    ),
    "gsheet.outbox_disk": (
        "Cannot write the Google Sheets outbox file: {exc}",
        "نوشتن فایل صف گوگل شیت ممکن نشد: {exc}",
    ),
    "gsheet.outbox_dropped": (
        "Google Sheets outbox is unavailable; {n} row(s) could not be queued for retry",
        "صف دیسکی گوگل شیت در دسترس نیست؛ {n} سطر برای ارسال مجدد ذخیره نشد",
    ),
    "storage.hint": (
        "Each PLC is stored in its own folder. The recommended monthly mode creates one "
        "Excel file per Jalali month with one sheet per day. New sheets/files are created "
        "when the row or size limit is reached.",
        "هر PLC در پوشه اختصاصی خود ذخیره می‌شود. حالت پیشنهادی «ماهانه» است: "
        "در هر ماه شمسی یک فایل اکسل و برای هر روز یک شیت با تاریخ شمسی.\n"
        "با رسیدن تعداد سطر به حد تعیین‌شده شیت جدید و با عبور از حجم مجاز فایل جدید ساخته می‌شود.",
    ),
    "storage.save_failed": (
        "Failed to save Excel file {path}: {exc}",
        "خطای ذخیره فایل اکسل {path}: {exc}",
    ),
    "storage.disk_full": (
        "The disk is full; could not save {path}: {exc}",
        "فضای دیسک پر است؛ ذخیره فایل {path} انجام نشد: {exc}",
    ),
    "excel.closed_for_write": (
        "Excel had the file open; it was closed to save: {path}",
        "فایل در اکسل باز بود؛ برای ذخیره به‌صورت خودکار بسته شد: {path}",
    ),
    "excel.pending_locked": (
        "Excel file is locked; {n} sample(s) kept in a temporary file until it can be saved",
        "فایل اکسل قفل است؛ {n} نمونه در یک فایل موقت نگه داشته شد تا بعداً ذخیره شود",
    ),
    "excel.spool_saved": (
        "{n} buffered sample(s) saved to {path}; they will be written automatically when the Excel file is free",
        "{n} نمونهٔ بافر‌شده در {path} ذخیره شد؛ به‌محض آزاد شدن فایل اکسل خودکار نوشته می‌شوند",
    ),
    "excel.spool_restored": (
        "{n} buffered sample(s) found in {path}; writing them back to Excel",
        "{n} نمونهٔ بافر‌شده در {path} پیدا شد؛ در حال بازنویسی در اکسل",
    ),
    "excel.spool_skipped": (
        "Skipped {n} damaged line(s) while restoring pending data: {path}",
        "{n} خط خراب هنگام بازیابی داده‌های در انتظار نادیده گرفته شد: {path}",
    ),
    "excel.spool_error": (
        "Could not write the temporary buffer {path}: {exc}",
        "نوشتن فایل موقت {path} انجام نشد: {exc}",
    ),
    # ------------------------------------------------------------------ errors
    "err.title": ("Error", "خطا"),
    "err.gsheet_url": (
        "Google Sheets URL must be the https /exec address of the deployed web app.",
        "آدرس گوگل شیت باید نشانی https و /exec مربوط به Web App منتشرشده باشد.",
    ),
    "err.name": ("PLC name is required.", "نام PLC را وارد کنید."),
    "err.name_dup": (
        "Another PLC already uses this name.",
        "PLC دیگری با این نام وجود دارد.",
    ),
    "err.tags": (
        "Add at least one tag to collect data.",
        "حداقل یک تگ برای برداشت داده اضافه کنید.",
    ),
    "err.tag_addr": ("Address of tag “{name}” is empty.", "آدرس تگ «{name}» خالی است."),
    "err.trigger_addr": (
        "Address of trigger “{name}” is invalid: {exc}",
        "آدرس تریگر «{name}» نامعتبر است: {exc}",
    ),
    "err.trigger_bit": (
        "S7 trigger must be a bit address (e.g. DB1.DBX0.0 or M10.0): {addr}",
        "تریگر S7 باید آدرس بیت باشد (مثلاً DB1.DBX0.0 یا M10.0): {addr}",
    ),
    "err.url": ("Endpoint URL is required.", "آدرس Endpoint را وارد کنید."),
    "err.ip": ("IP address is required.", "آدرس IP را وارد کنید."),
    "err.s7_addr": ("Invalid S7 address: {addr}", "آدرس S7 نامعتبر است: {addr}"),
    "err.s7_incomplete": ("Incomplete address: {addr}", "آدرس ناقص است: {addr}"),
    "err.s7_string_addr": (
        "String tags need a byte address such as DB1.DBB10 or MB10: {addr}",
        "تگ String به آدرس بایتی مثل DB1.DBB10 یا MB10 نیاز دارد: {addr}",
    ),
    "err.modbus_string_area": (
        "String tags need a register area (HR or IR) without a bit suffix: {addr}",
        "تگ String به ناحیهٔ رجیستری (HR یا IR) بدون پسوند بیت نیاز دارد: {addr}",
    ),
    "err.modbus_bit_dtype": (
        "A bit suffix (e.g. HR:10.3) is only valid for Bool tags: {addr}",
        "پسوند بیت (مثلاً HR:10.3) فقط برای تگ‌های Bool معتبر است: {addr}",
    ),
    "err.modbus_addr": (
        "Invalid Modbus address: {addr}",
        "آدرس Modbus نامعتبر است: {addr}",
    ),
    "err.modbus_exc": (
        "Modbus exception {code}: {text}",
        "استثنای Modbus {code}: {text}",
    ),
    "err.autostart": (
        "Could not update Windows autostart. Check registry permissions.",
        "تنظیم استارت خودکار ویندوز ناموفق بود. دسترسی به رجیستری بررسی شود.",
    ),
    "err.folder_open": ("Could not open folder: {exc}", "باز کردن پوشه ناموفق بود: {exc}"),
    # ----------------------------------------------------------------- settings
    "settings.title": ("Application settings", "تنظیمات برنامه"),
    "settings.data_root": ("Data folder:", "پوشه ذخیره داده‌ها:"),
    "settings.flush": ("Flush Excel buffer every:", "ذخیره موقت اکسل هر:"),
    "settings.language": ("Language:", "زبان:"),
    "settings.language_hint": (
        "Changing the language reloads the window.",
        "با تغییر زبان، پنجره دوباره بارگذاری می‌شود.",
    ),
    "settings.theme": ("Theme:", "تم:"),
    "settings.theme_light": ("Light", "روشن"),
    "settings.theme_dark": ("Dark", "تاریک"),
    "settings.calendar": ("Calendar:", "تقویم:"),
    "settings.cal_jalali": ("Jalali (Shamsi)", "هجری شمسی"),
    "settings.cal_gregorian": ("Gregorian (Miladi)", "میلادی"),
    "settings.cal_hijri": ("Hijri (Qamari)", "هجری قمری"),
    "settings.calendar_hint": (
        "Applies to Excel dates, file and sheet names, history and reports; "
        "UTC timestamps never change. Hijri (Qamari) is computed arithmetically "
        "and may differ by a day from local moon sighting.",
        "روی تاریخ اکسل، نام فایل و شیت، تاریخچه و گزارش‌ها اعمال می‌شود؛ "
        "ستون UTC تغییر نمی‌کند. تاریخ هجری قمری محاسباتی است و ممکن است "
        "یک روز با رؤیت محلی ماه اختلاف داشته باشد.",
    ),
    "settings.autostart": (
        "Start automatically with Windows (in system tray)",
        "شروع خودکار برنامه با روشن شدن ویندوز (در سینی سیستم)",
    ),
    "settings.autostart_min": (
        "Start minimized in the system tray",
        "شروع به‌صورت کوچک‌شده در سینی سیستم",
    ),
    "settings.prevent_sleep": (
        "Prevent system sleep while collecting data",
        "جلوگیری از خواب رفتن سیستم هنگام جمع‌آوری داده",
    ),
    "settings.notify": (
        "Global notification when a PLC disconnects",
        "اعلان سراسری هنگام قطع ارتباط PLC ها",
    ),
    "settings.check_updates": (
        "Check GitHub for updates at startup",
        "بررسی به‌روزرسانی از GitHub هنگام شروع",
    ),
    "settings.hint": (
        "Closing the window keeps the app running in the system tray. "
        "Use Quit in the tray menu to exit completely.",
        "برنامه هنگام بستن پنجره در سینی سیستم اجرا می‌ماند و با آیکون سینی قابل بازگشایی است.\n"
        "برای خروج کامل، از منوی آیکون سینی «خروج» را انتخاب کنید.",
    ),
    "settings.err_root": ("Select a data folder.", "پوشه ذخیره داده‌ها را انتخاب کنید."),
    "settings.select_folder": ("Select data folder", "پوشه ذخیره داده‌ها"),
    "settings.select_storage": ("Select storage folder", "انتخاب پوشه ذخیره"),
    # -------------------------------------------------------- backup / restore
    "backup.group": ("Backup & restore", "پشتیبان‌گیری و بازیابی"),
    "backup.do": ("Backup settings…", "پشتیبان‌گیری از تنظیمات…"),
    "backup.restore": ("Restore…", "بازیابی…"),
    "backup.hint": (
        "The backup contains all settings, PLC definitions, tags, trigger bits and "
        "storage options. Excel data files, counters and the history database are not "
        "included.",
        "فایل پشتیبان شامل تمام تنظیمات، تعریف PLC ها، تگ‌ها، بیت‌های تریگر و گزینه‌های "
        "ذخیره است.\nفایل‌های اکسل، شمارنده‌ها و پایگاه‌داده تاریخچه در آن قرار نمی‌گیرند.",
    ),
    "backup.default_name": (
        "PLC_Logger_Backup_{date}.zip",
        "PLC_Logger_Backup_{date}.zip",
    ),
    "backup.save_title": ("Save settings backup", "ذخیره پشتیبان تنظیمات"),
    "backup.open_title": ("Open settings backup", "باز کردن پشتیبان تنظیمات"),
    "backup.done": ("Backup saved:\n{path}", "پشتیبان ذخیره شد:\n{path}"),
    "backup.failed": ("Backup failed: {exc}", "پشتیبان‌گیری ناموفق بود: {exc}"),
    "backup.confirm": (
        "Restore settings from this backup?\nCurrent PLC definitions and settings "
        "will be replaced. Excel files and history are kept.",
        "تنظیمات از این پشتیبان بازیابی شود؟\nتعریف PLC ها و تنظیمات فعلی جایگزین می‌شوند. "
        "فایل‌های اکسل و تاریخچه حفظ می‌شوند.",
    ),
    "backup.restored": (
        "Backup restored. The window will reload to apply it.",
        "پشتیبان بازیابی شد. پنجره برای اعمال تنظیمات دوباره بارگذاری می‌شود.",
    ),
    "backup.invalid": ("Invalid backup file: {exc}", "فایل پشتیبان نامعتبر است: {exc}"),
    "store.corrupt": (
        "Config file could not be read and was kept at {path}: {exc}",
        "فایل تنظیمات خوانده نشد و در {path} نگه داشته شد: {exc}",
    ),
    "store.corrupt_restored": (
        "Config file was damaged; settings were restored from the last good backup. Damaged copy kept at {path}",
        "فایل تنظیمات آسیب دیده بود؛ تنظیمات از آخرین پشتیبان سالم بازیابی شد. نسخهٔ آسیب‌دیده در {path} نگه داشته شد",
    ),
    # ------------------------------------------------------------- Windows service
    "service.group": ("Windows service", "سرویس ویندوز"),
    "service.status": ("Status:", "وضعیت:"),
    "service.not_installed": ("Not installed", "نصب نشده"),
    "service.stopped": ("Stopped", "متوقف"),
    "service.running": ("Running", "در حال اجرا"),
    "service.pending": ("Changing…", "در حال تغییر…"),
    "service.install": ("Install / update", "نصب / به‌روزرسانی"),
    "service.start": ("Start", "شروع"),
    "service.stop": ("Stop", "توقف"),
    "service.remove": ("Remove", "حذف"),
    "service.hint": (
        "The service collects data without the window, starts with Windows and "
        "keeps running after logoff. Install, start, stop and remove require "
        "administrator rights.",
        "سرویس بدون نیاز به پنجره داده جمع می‌کند، با ویندوز شروع می‌شود و پس از "
        "خروج کاربر نیز اجرا می‌ماند. نصب، شروع، توقف و حذف نیاز به دسترسی Administrator دارد.",
    ),
    "service.error": ("Service operation failed: {msg}", "عملیات سرویس ناموفق بود: {msg}"),
    "service.start_timeout": (
        "Service did not reach the running state in time",
        "سرویس در زمان مقرر به وضعیت اجرا نرسید",
    ),
    "service.stop_timeout": (
        "Service did not reach the stopped state in time",
        "سرویس در زمان مقرر متوقف نشد",
    ),
    "service.unavailable": (
        "pywin32 is not installed; service features are unavailable.",
        "pywin32 نصب نیست؛ امکانات سرویس در دسترس نیست.",
    ),
    "service.started_db": ("Service started", "سرویس شروع شد"),
    "service.stopped_db": ("Service stopped", "سرویس متوقف شد"),
    "service.stopped_reason": (
        "Service stopped — reason: {reason}",
        "سرویس متوقف شد — علت: {reason}",
    ),
    "service.engine_running": (
        "Service engine started for {n} PLC(s)",
        "موتور سرویس برای {n} PLC شروع شد",
    ),
    # -------------------------------------------------------------- history tab
    "hist.all": ("All PLCs", "همه PLC ها"),
    "hist.from_ph": (
        "From date (YYYY-MM-DD)",
        "از تاریخ (YYYY-MM-DD)",
    ),
    "hist.to_ph": ("To date (YYYY-MM-DD)", "تا تاریخ (YYYY-MM-DD)"),
    "hist.col_time": ("Time", "زمان"),
    "hist.col_plc": ("PLC", "PLC"),
    "hist.col_level": ("Level", "سطح"),
    "hist.col_cat": ("Category", "دسته"),
    "hist.col_msg": ("Message", "پیام"),
    "hist.none": ("No events to show.", "رویدادی نمایش داده نشده است."),
    "hist.summary": (
        "{total} events (errors: {errors} — warnings: {warnings})",
        "{total} رویداد (خطا: {errors} — هشدار: {warnings})",
    ),
    "hist.default_name": ("PLC_Report_{date}.xlsx", "گزارش_PLC_{date}.xlsx"),
    "hist.save_title": ("Save report", "ذخیره گزارش"),
    "hist.save_fail": ("Could not save report: {exc}", "ذخیره گزارش ناموفق بود: {exc}"),
    "hist.exported": ("Report saved:\n{path}", "گزارش ذخیره شد:\n{path}"),
    "hist.empty": ("There are no events to export.", "رویدادی برای خروجی وجود ندارد."),
    "hist.clear": ("Clear history", "پاک کردن تاریخچه"),
    "hist.clear_confirm": (
        "Delete all communication history events?\n"
        "This cannot be undone. Excel data files are not affected.",
        "همه رویدادهای تاریخچه ارتباطات حذف شوند؟\n"
        "این عمل برگشت‌پذیر نیست. فایل‌های اکسل حذف نمی‌شوند.",
    ),
    "hist.clear_failed": (
        "Could not clear history: {exc}",
        "پاک کردن تاریخچه ناموفق بود: {exc}",
    ),
    "hist.bad_date": (
        "Date format must be like YYYY-MM-DD in the selected calendar.",
        "قالب تاریخ باید مانند YYYY-MM-DD و مطابق تقویم انتخاب‌شده باشد.",
    ),
    # ------------------------------------------------------- levels / categories
    "level.info": ("Info", "اطلاع"),
    "level.success": ("OK", "موفق"),
    "level.warning": ("Warning", "هشدار"),
    "level.error": ("Error", "خطا"),
    "cat.connection": ("Connection", "ارتباط"),
    "cat.storage": ("Storage", "ذخیره‌سازی"),
    "cat.app": ("App", "برنامه"),
    "cat.config": ("Config", "تنظیمات"),
    "cat.read": ("Read", "خواندن"),
    # ------------------------------------------------------------- conn labels
    "conn.opcua": ("OPC UA", "OPC UA"),
    "conn.s7": ("Direct S7", "S7 مستقیم"),
    "conn.modbus": ("Modbus TCP", "Modbus TCP"),
    "conn.sim": ("Simulator", "شبیه‌ساز"),
    "conn.sim_local": ("Local simulator", "شبیه‌ساز محلی"),
    # -------------------------------------------------------------------- excel
    "excel.date": ("Date", "تاریخ"),
    "excel.time": ("Time", "ساعت"),
    "excel.utc": ("UTC (ISO)", "UTC (ISO)"),
    "excel.seq": ("Seq", "شماره نمونه"),
    "excel.quality": ("Quality", "کیفیت"),
    "excel.note": ("Note", "یادداشت"),
    "excel.missing_tags": (
        "Data not received: {tags}",
        "داده دریافت نشد: {tags}",
    ),
    # ------------------------------------------------------- about / updates
    "about.title": ("About PLC Logger", "درباره PLC Logger"),
    "about.version": ("Version {version}", "نسخه {version}"),
    "about.description": (
        "Windows data logger for Siemens S7 and Modbus TCP PLCs, storing samples "
        "in Excel and mirroring them to Google Sheets.",
        "نرم‌افزار ثبت داده ویندوز برای PLC های Siemens S7 و Modbus TCP با ذخیره "
        "در اکسل و همگام‌سازی با گوگل‌شیت.",
    ),
    "about.author": ("Developer: {name}", "توسعه‌دهنده: {name}"),
    "about.license": ("License: {license}", "مجوز: {license}"),
    "about.update_idle": (
        "Press “Check for updates” to look for a newer version on GitHub.",
        "برای جست‌وجوی نسخهٔ جدید در GitHub دکمهٔ «بررسی به‌روزرسانی» را بزنید.",
    ),
    "about.check": ("Check for updates", "بررسی به‌روزرسانی"),
    "about.install": ("Download & install", "دانلود و نصب"),
    "about.checking": ("Checking GitHub …", "در حال بررسی GitHub…"),
    "about.up_to_date": (
        "You are running the latest version ({version}).",
        "شما آخرین نسخه ({version}) را اجرا می‌کنید.",
    ),
    "about.update_available": (
        "Version {version} is available on GitHub.",
        "نسخه {version} در GitHub موجود است.",
    ),
    "about.update_failed": (
        "Could not check for updates: {exc}",
        "بررسی به‌روزرسانی ناموفق بود: {exc}",
    ),
    "about.update_ssl": (
        "The HTTPS certificate could not be verified. Check the Windows date and "
        "time, VPN/proxy, or antivirus HTTPS inspection, then try again.",
        "گواهی HTTPS تأیید نشد. تاریخ و ساعت ویندوز، VPN/پروکسی یا بازرسی HTTPS "
        "آنتی‌ویروس را بررسی و دوباره تلاش کنید.",
    ),
    "about.downloading": ("Downloading the installer …", "در حال دانلود نصب‌کننده…"),
    "about.downloaded": (
        "Installer saved to {path}.",
        "نصب‌کننده در {path} ذخیره شد.",
    ),
    "about.download_failed": (
        "Download failed: {exc}",
        "دانلود ناموفق بود: {exc}",
    ),
    "about.install_confirm": (
        "Version {version} will be installed and PLC Logger will close. Continue?",
        "نسخه {version} نصب می‌شود و PLC Logger بسته خواهد شد. ادامه می‌دهید؟",
    ),
    "update.title": ("Update available", "به‌روزرسانی موجود است"),
    "update.available": (
        "PLC Logger {version} is available on GitHub. Open About to install it.",
        "نسخه {version} در GitHub موجود است. برای نصب، پنجرهٔ «درباره» را باز کنید.",
    ),
    # ------------------------------------------------------------------ report
    "report.events": ("Events", "رویدادها"),
    "report.summary": ("Summary", "خلاصه"),
    "report.h_date": ("Date", "تاریخ"),
    "report.h_time": ("Time", "ساعت"),
    "report.h_plc": ("PLC", "PLC"),
    "report.h_level": ("Level", "سطح"),
    "report.h_cat": ("Category", "دسته"),
    "report.h_msg": ("Message", "پیام"),
    "report.h_errors": ("Errors", "تعداد خطا"),
    "report.h_warnings": ("Warnings", "تعداد هشدار"),
    "report.h_total": ("Total events", "کل رویدادها"),
    "report.h_last": ("Last event", "آخرین رویداد"),
    # -------------------------------------------------------------------- test
    "test.button": ("Test connection", "تست اتصال"),
    "test.running": ("Testing…", "در حال تست…"),
    "test.title": ("Connection test", "تست اتصال"),
    "test.ok": ("Connection successful.", "اتصال با موفقیت برقرار شد."),
    "test.sim": ("Simulator always connects.", "شبیه‌ساز همیشه متصل است."),
    "test.fail": ("Connection failed:\n{msg}", "اتصال ناموفق:\n{msg}"),
    # ------------------------------------------------------------------- delete
    "delete.title": ("Delete PLC", "حذف PLC"),
    "delete.body": (
        "Delete PLC “{name}”?\nSaved Excel files are kept.",
        "PLC «{name}» حذف شود؟\nفایل‌های اکسل ذخیره‌شده حذف نمی‌شوند.",
    ),
    # ------------------------------------------------------------ clear errors
    "clear_errors.title": ("Clear error count", "پاک کردن شمارنده خطا"),
    "clear_errors.body": (
        "Clear the error count for PLC “{name}” (currently {count})?\n"
        "This cannot be undone.",
        "شمارنده خطای PLC «{name}» (اکنون {count}) پاک شود؟\n"
        "این عمل برگشت‌پذیر نیست.",
    ),
    # -------------------------------------------------------------------- tray
    "notify.disconnect_title": ("PLC disconnected", "قطع ارتباط PLC"),
    "notify.disconnect_body": ("{name}\n{message}", "{name}\n{message}"),
    "notify.tray_hint": (
        "The app keeps running in the system tray. "
        "Choose Quit from the tray menu to exit completely.",
        "برنامه در سینی سیستم در حال اجراست. "
        "برای خروج کامل از منوی آیکون سینی «خروج» را انتخاب کنید.",
    ),
    # ------------------------------------------------------------------- guide
    "guide.title": ("User guide", "راهنمای استفاده"),
    # ---------------------------------------------------------- lifecycle / outage
    "lifecycle.app_report": (
        "Previous outage: {reason}; duration: {duration}",
        "وقفه قبلی برنامه: {reason}؛ مدت: {duration}",
    ),
    "lifecycle.service_report": (
        "Previous service outage: {reason}; duration: {duration}",
        "وقفه قبلی سرویس: {reason}؛ مدت: {duration}",
    ),
    "lifecycle.reason.app_user_exit": (
        "application closed by user",
        "برنامه توسط کاربر بسته شد",
    ),
    "lifecycle.reason.app_external_exit": (
        "application closed externally (installer, update or command)",
        "برنامه به‌صورت بیرونی بسته شد (نصب‌کننده، به‌روزرسانی یا فرمان)",
    ),
    "lifecycle.reason.service_stop": (
        "service stopped by user or system",
        "سرویس توسط کاربر یا سیستم متوقف شد",
    ),
    "lifecycle.reason.system_shutdown": (
        "Windows shutdown or restart",
        "خاموش شدن یا راه‌اندازی مجدد ویندوز",
    ),
    "lifecycle.reason.power_loss": (
        "power outage or unexpected system shutdown",
        "قطع برق یا خاموشی غیرمنتظره سیستم",
    ),
    "lifecycle.reason.unexpected_stop": (
        "unexpected termination (crash or forced close)",
        "بسته شدن غیرمنتظره (کرش یا بستن اجباری)",
    ),
    "lifecycle.dur_day": ("{n} d", "{n} روز"),
    "lifecycle.dur_hour": ("{n} h", "{n} ساعت"),
    "lifecycle.dur_minute": ("{n} min", "{n} دقیقه"),
    "lifecycle.dur_second": ("{n} s", "{n} ثانیه"),
    "lifecycle.dur_sep": (", ", " و "),
    # ------------------------------------------------------------- sample data
    "sample.name": ("Sample PLC (Simulator)", "PLC نمونه (شبیه‌ساز)"),
    "sample.temp": ("Temperature", "دما"),
    "sample.pressure": ("Pressure", "فشار"),
    "sample.status": ("Status", "وضعیت"),
    "sample.mode": ("Mode", "حالت"),
}


def get_language() -> str:
    return _LANG


def set_language(lang: str) -> None:
    global _LANG
    _LANG = "fa" if str(lang or "").lower().startswith("fa") else "en"


def is_rtl() -> bool:
    return _LANG == "fa"


def t(key: str, **kwargs) -> str:
    pair = _STRINGS.get(key)
    if pair is None:
        return key
    text = pair[1] if _LANG == "fa" else pair[0]
    if kwargs:
        try:
            return text.format(**kwargs)
        except (KeyError, IndexError):
            return text
    return text


def variants(key: str) -> tuple[str, str]:
    return _STRINGS.get(key, (key, key))
