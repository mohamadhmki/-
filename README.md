# AI Video Studio API + APK

منصة monorepo أولية قابلة للتشغيل لتجربة مسار توليد الفيديو من تطبيق Flutter إلى FastAPI. يعمل المسار الافتراضي محليًا بمزودات **mock** صريحة: يولّد الفيديو بطاقة عنوان MP4 حقيقية بواسطة FFmpeg، ويولّد TTS ملف WAV صامتًا للاختبار. هذا ليس نموذج توليد فيديو أو صوت ذكاء اصطناعي. واجهات المزودات الخارجية مدرجة كنقاط توسعة وإعدادات بيئية؛ يلزم تطوير/تركيب adapter خاص بكل مزود قبل أن تنتج مفاتيحه محتوى حقيقيًا.

## المحتويات

- `backend/`: FastAPI، Pydantic، SQLAlchemy، Alembic، Celery، PostgreSQL/SQLite، تسجيل دخول API key/JWT، وتوليد mock.
- `mobile/`: تطبيق Flutter مع Riverpod وDio وHive وvideo_player وshare_plus وfile_picker.
- `infra/docker-compose.yml`: API، عامل Celery، PostgreSQL، Redis، وMinIO مع تخزين artifacts في MinIO.
- `scripts/`: تشغيل عينة، seed، وبناء APK.
- `.github/workflows/ci.yml`: اختبارات Python وبناء Docker وAPK release ورفع artifact.
- `docs/` و` samples/`: المعمارية والأمان وطلبات المثال وPostman collection.

## التشغيل المحلي (Docker)

المتطلبات: Docker Engine/Compose plugin، وGit. من جذر المستودع:

```bash
cp .env.example .env
# غيّر APP_SECRET_KEY إلى قيمة عشوائية، وضع API_KEY إذا أردت حماية endpoints.
docker compose -f infra/docker-compose.yml up --build
```

الخدمة: `http://localhost:8000`، وOpenAPI UI: `http://localhost:8000/docs`، وMinIO console: `http://localhost:9001` (بيانات الدخول الافتراضية محلية فقط: `minioadmin`/`minioadmin`). أول طلب يولّد bucket في MinIO تلقائيًا. يستعمل API وworker volume مشتركًا للاحتفاظ بالملفات، ويرفع الفيديو النهائي إلى MinIO.

جرّب توليد فيديو تجريبي وتنزيله:

```bash
./scripts/generate_sample.sh
# أو مرّر API_KEY بعد تفعيله في .env:
API_KEY='your-local-key' ./scripts/generate_sample.sh
```

### تشغيل backend بدون Docker

يتطلب Python 3.11+ وFFmpeg/ffprobe، مع PostgreSQL/Redis اختياريين عند استخدام إعداداتهما. SQLite افتراضيًا، ويعمل المسار ضمن العملية إن لم يُفعّل Celery:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cd backend
uvicorn app.main:app --reload
```

لإنشاء الجداول عبر Alembic: `cd backend && alembic upgrade head`. أما تشغيل Compose فينشئ الجداول آليًا عند بدء API.

## API المختصر

عند تعيين `API_KEY`، أرسل `X-API-Key: <key>` أو استخدم JWT. عندما يكون فارغًا، المصادقة مفتوحة لتسهيل التطوير المحلي فقط؛ لا تنشر بهذه الحالة.

```bash
curl -X POST http://localhost:8000/v1/videos/generate \
  -H 'Content-Type: application/json' \
  -d @samples/generate_video.json
# انسخ job_id من الرد، ثم:
curl http://localhost:8000/v1/jobs/JOB_ID
# بعد completed:
curl -L http://localhost:8000/v1/videos/VIDEO_ID -o output.mp4
```

`POST /v1/videos/generate` يعيد 202 و`job_id`؛ المهام تحفظ في PostgreSQL وتُنفذ عبر Celery/Redis أو FastAPI background worker في الوضع المحلي. يمكن تتبعها عبر `GET /v1/jobs/{id}` أو `GET /v1/jobs/{id}/events` (SSE). المسار: moderation → التخطيط → FFmpeg mock → QC → تخزين محلي/MinIO.

واجهات متاحة: `POST /v1/videos/generate`, `GET /v1/jobs/{id}`, `GET /v1/jobs/{id}/events`, `GET /v1/videos/{id}`, `POST /v1/tts`, `POST /v1/transcribe`, `POST /v1/translate`, `POST /v1/edit`, `GET /v1/voices`, `GET /v1/languages`, `GET /v1/templates`, `GET /v1/video-kinds`, `POST/GET /v1/projects`, `POST/GET /v1/webhooks`, `POST /v1/auth/token`, و`GET /health`.

نماذج تشغيلية وحدودها: التوليد mock ينتج بطاقة عنوان فقط مهما كان النوع؛ `kind` وlanguage registry قابلة للتوسعة. TTS mock ملف صامت، وSTT mock يرجع نتيجة فارغة مع تحذير. الترجمة mock تعيد النص الأصلي وتحذّر بذلك. FFmpeg edit يدعم merge/grayscale/denoise/subtitle overlay؛ `normalize` متاح لمصادر فيها مسار صوت. قوائم أنواع الفيديو واللهجات لا تعني أن كل مزود واقعي موصول. `source_url` و`image_url` و`music_url` لا تستورد ملفات بعيدة تلقائيًا (تقليلًا لمخاطر SSRF). راجع [حدود الميزات وخريطة التوسعة](docs/architecture.md).

مجموعة Postman: `samples/postman_collection.json`. قوالب الطلبات: `samples/generate_video.json`.

## تطبيق Flutter وبناء APK

التطبيق يدعم المشاريع، وصف الفيديو، النوع واللغة واللهجة والنسبة والمدة، موافقة avatar الصريحة، حالة المهمة، معاينة الفيديو ومشاركة الرابط، وتعيين API Base URL وAPI Key. عنوان المحاكي الافتراضي `http://10.0.2.2:8000`؛ على جهاز فعلي استخدم عنوان IP للخادم.

يتطلب البناء المحلي Flutter stable وAndroid SDK/Java المناسبين:

```bash
./scripts/build_apk.sh
```

إن لم يوجد مجلد `mobile/android`، ينشئه السكربت من Flutter SDK. عند نجاح البناء يظهر الملف في `mobile/build/app/outputs/flutter-apk/app-release.apk`. لم تتوفر Flutter/Android SDK في بيئة إنشاء هذا المستودع، لذلك لم يُنتج APK هنا. GitHub Actions يبنيه على push/PR/tag ويرفع artifact باسم `ai-video-studio-release-apk` من تبويب Actions.

### توقيع APK في CI

أنشئ keystore خارج المستودع، ثم خزّن القيم التالية في **Settings → Secrets and variables → Actions**:

- `ANDROID_KEYSTORE_BASE64`: محتوى keystore بعد Base64.
- `ANDROID_KEYSTORE_PASSWORD`: كلمة مرور keystore.
- `ANDROID_KEY_ALIAS`: اسم المفتاح.
- `ANDROID_KEY_PASSWORD`: كلمة مرور المفتاح.

يوقع workflow APK بعد البناء عند وجود keystore secret. لا تحفظ keystore أو كلمات المرور في Git. بدون هذه الأسرار ينتج CI APK تجريبيًا بمفتاح debug وليس بمفتاح نشر خاص.

## الإعدادات ومفاتيح المزودين

انسخ `.env.example` إلى `.env`. لا تضف مفاتيح حقيقية إلى المستودع. `GENERATION_PROVIDER` و`TTS_PROVIDER` افتراضيًا `mock`. إعدادات Runway/Pika/Luma/ElevenLabs/Azure/Google/Hugging Face أمثلة لحقن الأسرار، وليست تكاملات جاهزة: لا يوجد adapter خارجي مضمّن حاليًا. إضافة مزود تتطلب تنفيذ العقد في `backend/app/providers.py` وربطه بـ `get_video_provider()` أو `get_tts_provider()`، مع اختبار وثائق المزود. مكتبات المعالجة الإضافية (MoviePy/Pydub/Librosa/OpenCV/faster-whisper) اختيارية في `backend/requirements-media.txt` لتجنب تنزيل حزم ML ثقيلة عند التشغيل الافتراضي. يدعم التخزين S3-compatible عند ضبط `STORAGE_*`؛ Compose يجهز MinIO تلقائيًا.

## الاختبارات واستكشاف الأخطاء

```bash
cd backend
pip install -r requirements-dev.txt
ruff check app tests migrations
pytest -q
```

- `docker compose ... logs -f backend worker`: سجلات التطبيق والعامل.
- إذا بقيت المهمة فاشلة: راجع `error` في `/v1/jobs/{id}`؛ يلزم FFmpeg للمسار المحلي.
- `401`: تحقق من `API_KEY` و`X-API-Key`; أعد إنشاء الحاوية بعد تعديل `.env`.
- `503` من خدمات خارجية: لا توجد موصلات خارجية حقيقية في هذه النسخة، استخدم mock أو أضف adapter.
- لا يبدأ Compose: تأكد من Docker daemon ومن توفر المنافذ `8000`, `9000`, `9001`.
- تطبيق الهاتف: استخدم `10.0.2.2` لمحاكي Android، لا `localhost`.
- بيانات Compose الافتراضية للاستخدام المحلي فقط؛ غيّر كلمات مرور PostgreSQL وMinIO ومفتاح التطبيق قبل أي نشر.
