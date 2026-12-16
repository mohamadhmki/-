import 'dart:async';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:share_plus/share_plus.dart';
import 'package:video_player/video_player.dart';

import 'api.dart';

class StudioApp extends ConsumerWidget {
  const StudioApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final locale = ref.watch(settingsBoxProvider).get('locale', defaultValue: 'ar')!;
    return MaterialApp(
      title: 'AI Video Studio',
      locale: Locale(locale),
      supportedLocales: const [Locale('ar'), Locale('en')],
      localizationsDelegates: GlobalMaterialLocalizations.delegates,
      theme: ThemeData(colorSchemeSeed: Colors.indigo, useMaterial3: true),
      home: const StudioHome(),
    );
  }
}

class StudioHome extends ConsumerStatefulWidget {
  const StudioHome({super.key});

  @override
  ConsumerState<StudioHome> createState() => _StudioHomeState();
}

class _StudioHomeState extends ConsumerState<StudioHome> {
  int _tab = 0;
  @override
  Widget build(BuildContext context) {
    final pages = [
      const ChatStudioPage(),
      const LoginPage(),
      const ProjectsPage(),
      const CreateVideoPage(),
      const SettingsPage(),
    ];
    return Scaffold(
      appBar: AppBar(title: const Text('AI Video Studio')),
      body: SafeArea(child: pages[_tab]),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _tab,
        onDestinationSelected: (index) => setState(() => _tab = index),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.chat_bubble_outline), label: 'Chat'),
          NavigationDestination(icon: Icon(Icons.login), label: 'Login'),
          NavigationDestination(icon: Icon(Icons.folder), label: 'Projects'),
          NavigationDestination(icon: Icon(Icons.movie_creation), label: 'Create'),
          NavigationDestination(icon: Icon(Icons.settings), label: 'Settings'),
        ],
      ),
    );
  }
}

class ChatStudioPage extends ConsumerStatefulWidget {
  const ChatStudioPage({super.key});

  @override
  ConsumerState<ChatStudioPage> createState() => _ChatStudioPageState();
}

class _ChatStudioPageState extends ConsumerState<ChatStudioPage> {
  final message = TextEditingController();
  final messages = <Map<String, dynamic>>[];
  bool loading = false;

  @override
  void dispose() {
    message.dispose();
    super.dispose();
  }

  Future<void> _send() async {
    final text = message.text.trim();
    if (text.isEmpty || loading) return;
    setState(() {
      messages.add({'role': 'user', 'text': text});
      loading = true;
    });
    message.clear();
    try {
      final api = ref.read(apiProvider);
      final chat = await api.chat(text);
      final intent = chat['intent'] as String;
      if (intent == 'image') {
        final image = await api.generateImage(prompt: text, aspectRatio: '1:1');
        setState(() => messages.add({
              'role': 'assistant',
              'text': chat['reply'],
              'image': image,
            }));
      } else if (intent == 'video') {
        final job = await api.generate(
          prompt: text,
          kind: 'text-to-video',
          language: 'ar',
          aspectRatio: '16:9',
          duration: 5,
        );
        setState(() => messages.add({
              'role': 'assistant',
              'text': '${chat['reply']}\nJob: ${job['job_id']}',
              'jobId': job['job_id'],
            }));
      } else {
        setState(() => messages.add({'role': 'assistant', 'text': chat['reply']}));
      }
    } on DioException catch (error) {
      if (mounted) _showError(context, error);
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final isRtl = Directionality.of(context) == TextDirection.rtl;
    return Column(
      children: [
        Container(
          width: double.infinity,
          padding: const EdgeInsets.all(16),
          color: Theme.of(context).colorScheme.surfaceContainerHighest,
          child: const Text(
            'استوديو المحادثة الذكي',
            textAlign: TextAlign.center,
            style: TextStyle(fontWeight: FontWeight.bold),
          ),
        ),
        Expanded(
          child: ListView.builder(
            padding: const EdgeInsets.all(16),
            itemCount: messages.length + (loading ? 1 : 0),
            itemBuilder: (context, index) {
              if (index == messages.length) {
                return const Align(
                  alignment: Alignment.centerLeft,
                  child: Padding(
                    padding: EdgeInsets.all(8),
                    child: CircularProgressIndicator(),
                  ),
                );
              }
              final item = messages[index];
              final assistant = item['role'] == 'assistant';
              final image = item['image'] as Uint8List?;
              return Align(
                alignment: assistant ? Alignment.centerLeft : Alignment.centerRight,
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 720),
                  child: Card(
                    color: assistant
                        ? Theme.of(context).colorScheme.secondaryContainer
                        : Theme.of(context).colorScheme.primaryContainer,
                    child: Padding(
                      padding: const EdgeInsets.all(12),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          Text(item['text'] as String,
                              textDirection: isRtl ? TextDirection.rtl : TextDirection.ltr),
                          if (image != null) ...[
                            const SizedBox(height: 10),
                            Image.memory(image, fit: BoxFit.contain),
                          ],
                          if (item['jobId'] != null)
                            TextButton(
                              onPressed: () => Navigator.of(context).push(MaterialPageRoute(
                                builder: (_) => JobChatPreviewPage(jobId: item['jobId'] as String),
                              )),
                              child: const Text('متابعة حالة الفيديو'),
                            ),
                        ],
                      ),
                    ),
                  ),
                ),
              );
            },
          ),
        ),
        Padding(
          padding: const EdgeInsets.all(12),
          child: Row(
            children: [
              Expanded(
                child: TextField(
                  controller: message,
                  minLines: 1,
                  maxLines: 4,
                  textInputAction: TextInputAction.send,
                  onSubmitted: (_) => _send(),
                  decoration: const InputDecoration(
                    hintText: 'اكتب طلباً: أنشئ صورة أو فيديو...',
                    border: OutlineInputBorder(),
                  ),
                ),
              ),
              const SizedBox(width: 8),
              IconButton.filled(
                onPressed: loading ? null : _send,
                icon: const Icon(Icons.send),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

class JobChatPreviewPage extends ConsumerStatefulWidget {
  const JobChatPreviewPage({required this.jobId, super.key});
  final String jobId;

  @override
  ConsumerState<JobChatPreviewPage> createState() => _JobChatPreviewPageState();
}

class _JobChatPreviewPageState extends ConsumerState<JobChatPreviewPage> {
  Map<String, dynamic>? job;
  Timer? poller;

  @override
  void initState() {
    super.initState();
    _poll();
    poller = Timer.periodic(const Duration(seconds: 2), (_) => _poll());
  }

  Future<void> _poll() async {
    try {
      final result = await ref.read(apiProvider).getJob(widget.jobId);
      if (!mounted) return;
      setState(() => job = result);
      if (result['status'] == 'completed' || result['status'] == 'failed') poller?.cancel();
    } on DioException catch (error) {
      poller?.cancel();
      if (mounted) _showError(context, error);
    }
  }

  @override
  void dispose() {
    poller?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('حالة المهمة')),
        body: Center(
          child: job == null
              ? const CircularProgressIndicator()
              : job!['video_id'] != null
                  ? FilledButton(
                      onPressed: () => Navigator.of(context).push(MaterialPageRoute(
                        builder: (_) => PreviewPage(videoId: job!['video_id'] as String),
                      )),
                      child: const Text('معاينة ومشاركة الفيديو'),
                    )
                  : Padding(
                      padding: const EdgeInsets.all(24),
                      child: Text('${job!['status']} · ${job!['stage']}',
                          textAlign: TextAlign.center),
                    ),
        ),
      );
}

class ProjectsPage extends ConsumerStatefulWidget {
  const ProjectsPage({super.key});

  @override
  ConsumerState<ProjectsPage> createState() => _ProjectsPageState();
}

class _ProjectsPageState extends ConsumerState<ProjectsPage> {
  late Future<List<dynamic>> projects;

  @override
  void initState() {
    super.initState();
    projects = ref.read(apiProvider).getProjects();
  }

  Future<void> _addProject() async {
    final name = TextEditingController();
    final result = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('New project'),
        content: TextField(controller: name, decoration: const InputDecoration(labelText: 'Name')),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('Create')),
        ],
      ),
    );
    if (result != true || name.text.trim().isEmpty) return;
    try {
      await ref.read(apiProvider).createProject(name.text.trim());
      setState(() => projects = ref.read(apiProvider).getProjects());
    } on DioException catch (error) {
      if (mounted) _showError(context, error);
    }
  }

  @override
  Widget build(BuildContext context) => RefreshIndicator(
        onRefresh: () async => setState(() => projects = ref.read(apiProvider).getProjects()),
        child: FutureBuilder<List<dynamic>>(
          future: projects,
          builder: (context, snapshot) {
            if (snapshot.hasError) return _ErrorPanel(message: snapshot.error.toString());
            if (!snapshot.hasData) return const Center(child: CircularProgressIndicator());
            final items = snapshot.data!;
            return ListView(
              padding: const EdgeInsets.all(16),
              children: [
                FilledButton.icon(onPressed: _addProject, icon: const Icon(Icons.add), label: const Text('New project')),
                const SizedBox(height: 12),
                if (items.isEmpty) const Padding(
                  padding: EdgeInsets.all(24),
                  child: Text('No projects yet. Create one or start generating a video.'),
                ),
                ...items.map((item) => Card(
                      child: ListTile(
                        leading: const Icon(Icons.video_library),
                        title: Text(item['name'] as String),
                        subtitle: Text(item['description'] as String? ?? ''),
                      ),
                    )),
              ],
            );
          },
        ),
      );
}

class CreateVideoPage extends ConsumerStatefulWidget {
  const CreateVideoPage({super.key});

  @override
  ConsumerState<CreateVideoPage> createState() => _CreateVideoPageState();
}

class _CreateVideoPageState extends ConsumerState<CreateVideoPage> {
  final prompt = TextEditingController();
  String kind = 'text-to-video';
  String language = 'en';
  String aspect = '16:9';
  String? dialect;
  String? voiceId;
  String? templateId;
  String? projectId;
  int duration = 5;
  bool consent = false;
  bool loading = false;
  String? jobId;
  Map<String, dynamic>? job;
  Timer? poller;
  late Future<List<dynamic>> templates;
  late Future<List<dynamic>> voices;
  late Future<List<dynamic>> projects;
  static const kinds = [
    'text-to-video', 'image-to-video', 'avatar-presenter', 'explainer', 'slideshow', 'ad',
    'reel', 'educational', 'documentary', 'animation', 'subtitles-dubbing', 'music-video',
    'podcast-clip', 'social-template', 'screen-enhancement', 'auto-caption',
    'video-translation', 'repurpose',
  ];

  @override
  void initState() {
    super.initState();
    final api = ref.read(apiProvider);
    templates = api.getTemplates();
    voices = api.getVoices();
    projects = api.getProjects();
  }

  @override
  void dispose() {
    poller?.cancel();
    prompt.dispose();
    super.dispose();
  }

  Future<void> _generate() async {
    if (prompt.text.trim().isEmpty) return;
    setState(() { loading = true; job = null; });
    try {
      final response = await ref.read(apiProvider).generate(
        prompt: prompt.text.trim(), kind: kind, language: language, aspectRatio: aspect,
        duration: duration, dialect: dialect, voiceId: voiceId, templateId: templateId,
        projectId: projectId,
        avatarConsent: consent,
      );
      jobId = response['job_id'] as String;
      poller?.cancel();
      poller = Timer.periodic(const Duration(seconds: 2), (_) => _checkJob());
      await _checkJob();
    } on DioException catch (error) {
      if (mounted) _showError(context, error);
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  Future<void> _checkJob() async {
    if (jobId == null) return;
    try {
      final result = await ref.read(apiProvider).getJob(jobId!);
      if (!mounted) return;
      setState(() => job = result);
      if (result['status'] == 'completed' || result['status'] == 'failed') poller?.cancel();
    } on DioException catch (error) {
      poller?.cancel();
      if (mounted) _showError(context, error);
    }
  }

  Future<void> _pickSource() async {
    final picked = await FilePicker.platform.pickFiles(type: FileType.media);
    if (picked != null && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
        content: Text('Source upload is not available in the local mock provider.'),
      ));
    }
  }

  @override
  Widget build(BuildContext context) => ListView(
        padding: const EdgeInsets.all(16),
        children: [
          TextField(controller: prompt, minLines: 3, maxLines: 6, decoration: const InputDecoration(
            labelText: 'Describe your video', border: OutlineInputBorder(),
          )),
          const SizedBox(height: 12),
          OutlinedButton.icon(onPressed: _pickSource, icon: const Icon(Icons.attach_file), label: const Text('Choose source media')),
          DropdownButtonFormField<String>(
            value: kind,
            decoration: const InputDecoration(labelText: 'Video type'),
            items: kinds.map((item) => DropdownMenuItem(value: item, child: Text(item))).toList(),
            onChanged: (value) => setState(() => kind = value ?? kind),
          ),
          const SizedBox(height: 12),
          DropdownButtonFormField<String>(
            value: language,
            decoration: const InputDecoration(labelText: 'Language'),
            items: const [
              DropdownMenuItem(value: 'ar', child: Text('العربية')),
              DropdownMenuItem(value: 'en', child: Text('English')),
              DropdownMenuItem(value: 'fr', child: Text('Français')),
              DropdownMenuItem(value: 'es', child: Text('Español')),
              DropdownMenuItem(value: 'de', child: Text('Deutsch')),
              DropdownMenuItem(value: 'tr', child: Text('Türkçe')),
              DropdownMenuItem(value: 'hi', child: Text('हिन्दी')),
              DropdownMenuItem(value: 'ur', child: Text('اردو')),
              DropdownMenuItem(value: 'id', child: Text('Bahasa Indonesia')),
              DropdownMenuItem(value: 'zh', child: Text('中文')),
              DropdownMenuItem(value: 'ja', child: Text('日本語')),
              DropdownMenuItem(value: 'ko', child: Text('한국어')),
              DropdownMenuItem(value: 'pt', child: Text('Português')),
              DropdownMenuItem(value: 'it', child: Text('Italiano')),
              DropdownMenuItem(value: 'ru', child: Text('Русский')),
              DropdownMenuItem(value: 'nl', child: Text('Nederlands')),
              DropdownMenuItem(value: 'bn', child: Text('বাংলা')),
              DropdownMenuItem(value: 'sw', child: Text('Kiswahili')),
            ],
            onChanged: (value) => setState(() => language = value ?? language),
          ),
          if (language == 'ar')
            DropdownButtonFormField<String?>(
              value: dialect,
              decoration: const InputDecoration(labelText: 'Arabic dialect'),
              items: const [
                DropdownMenuItem(value: null, child: Text('Standard Arabic')),
                DropdownMenuItem(value: 'egyptian', child: Text('Egyptian')),
                DropdownMenuItem(value: 'gulf', child: Text('Gulf')),
                DropdownMenuItem(value: 'levantine', child: Text('Levantine')),
                DropdownMenuItem(value: 'moroccan', child: Text('Moroccan')),
                DropdownMenuItem(value: 'iraqi', child: Text('Iraqi')),
                DropdownMenuItem(value: 'yemeni', child: Text('Yemeni')),
                DropdownMenuItem(value: 'sudanese', child: Text('Sudanese')),
                DropdownMenuItem(value: 'libyan', child: Text('Libyan')),
                DropdownMenuItem(value: 'tunisian', child: Text('Tunisian')),
                DropdownMenuItem(value: 'algerian', child: Text('Algerian')),
              ],
              onChanged: (value) => setState(() => dialect = value),
            ),
          DropdownButtonFormField<String>(
            value: aspect,
            decoration: const InputDecoration(labelText: 'Aspect ratio'),
            items: const ['16:9', '9:16', '1:1'].map((value) => DropdownMenuItem(value: value, child: Text(value))).toList(),
            onChanged: (value) => setState(() => aspect = value ?? aspect),
          ),
          FutureBuilder<List<dynamic>>(
            future: templates,
            builder: (context, snapshot) {
              if (snapshot.hasError) return Text('Template list unavailable: ${snapshot.error}');
              if (!snapshot.hasData) return const SizedBox.shrink();
              final items = snapshot.data!;
              return DropdownButtonFormField<String?>(
                value: templateId,
                decoration: const InputDecoration(labelText: 'Template'),
                items: [
                  const DropdownMenuItem<String?>(value: null, child: Text('No template')),
                  ...items.map((item) => DropdownMenuItem<String?>(
                    value: item['id'] as String,
                    child: Text(item['name'] as String),
                  )),
                ],
                onChanged: (value) => setState(() => templateId = value),
              );
            },
          ),
          FutureBuilder<List<dynamic>>(
            future: voices,
            builder: (context, snapshot) {
              if (snapshot.hasError) return Text('Voice list unavailable: ${snapshot.error}');
              if (!snapshot.hasData) return const SizedBox.shrink();
              final items = snapshot.data!;
              return DropdownButtonFormField<String?>(
                value: voiceId,
                decoration: const InputDecoration(labelText: 'Voice'),
                items: [
                  const DropdownMenuItem<String?>(value: null, child: Text('Default voice')),
                  ...items.map((item) => DropdownMenuItem<String?>(
                    value: item['id'] as String,
                    child: Text(item['name'] as String),
                  )),
                ],
                onChanged: (value) => setState(() => voiceId = value),
              );
            },
          ),
          FutureBuilder<List<dynamic>>(
            future: projects,
            builder: (context, snapshot) {
              if (snapshot.hasError) return Text('Project list unavailable: ${snapshot.error}');
              if (!snapshot.hasData) return const SizedBox.shrink();
              return DropdownButtonFormField<String?>(
                value: projectId,
                decoration: const InputDecoration(labelText: 'Project'),
                items: [
                  const DropdownMenuItem<String?>(value: null, child: Text('No project')),
                  ...snapshot.data!.map((item) => DropdownMenuItem<String?>(
                    value: item['id'] as String,
                    child: Text(item['name'] as String),
                  )),
                ],
                onChanged: (value) => setState(() => projectId = value),
              );
            },
          ),
          Slider(
            value: duration.toDouble(), min: 2, max: 30, divisions: 28,
            label: '$duration seconds',
            onChanged: (value) => setState(() => duration = value.round()),
          ),
          if (kind == 'avatar-presenter')
            CheckboxListTile(
              value: consent,
              onChanged: (value) => setState(() => consent = value ?? false),
              title: const Text('I have consent to use this avatar likeness'),
            ),
          const SizedBox(height: 8),
          FilledButton.icon(
            onPressed: loading ? null : _generate,
            icon: const Icon(Icons.auto_awesome),
            label: Text(loading ? 'Submitting…' : 'Generate video'),
          ),
          if (job != null) ...[
            const SizedBox(height: 20),
            Card(child: ListTile(
              title: Text('Job: ${job!['status']}'),
              subtitle: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text('${job!['stage']} · ${((job!['progress'] as num) * 100).round()}%'),
                LinearProgressIndicator(value: (job!['progress'] as num).toDouble()),
              ]),
            )),
            if (job!['video_id'] != null)
              FilledButton(
                onPressed: () => Navigator.of(context).push(MaterialPageRoute(
                  builder: (_) => PreviewPage(videoId: job!['video_id'] as String),
                )),
                child: const Text('Preview and share'),
              ),
            if (job!['error'] != null) Text(job!['error'] as String, style: const TextStyle(color: Colors.red)),
          ],
        ],
      );
}

class PreviewPage extends ConsumerStatefulWidget {
  const PreviewPage({required this.videoId, super.key});
  final String videoId;

  @override
  ConsumerState<PreviewPage> createState() => _PreviewPageState();
}

class _PreviewPageState extends ConsumerState<PreviewPage> {
  VideoPlayerController? controller;

  @override
  void initState() {
    super.initState();
    final api = ref.read(apiProvider);
    controller = VideoPlayerController.networkUrl(
      Uri.parse(api.videoUrl(widget.videoId)),
      httpHeaders: {
        if (api.apiKey.isNotEmpty) 'X-API-Key': api.apiKey,
        if (api.token.isNotEmpty) 'Authorization': 'Bearer ${api.token}',
      },
    )..initialize().then((_) { if (mounted) setState(() {}); });
  }

  @override
  void dispose() {
    controller?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('Video preview'), actions: [
          IconButton(
            icon: const Icon(Icons.share),
            onPressed: () => Share.share(ref.read(apiProvider).videoUrl(widget.videoId)),
          ),
        ]),
        body: Center(
          child: controller?.value.isInitialized == true
              ? AspectRatio(
                  aspectRatio: controller!.value.aspectRatio,
                  child: Stack(alignment: Alignment.center, children: [
                    VideoPlayer(controller!),
                    IconButton.filled(
                      onPressed: () => setState(() => controller!.value.isPlaying
                          ? controller!.pause() : controller!.play()),
                      icon: Icon(controller!.value.isPlaying ? Icons.pause : Icons.play_arrow),
                    ),
                  ]),
                )
              : const CircularProgressIndicator(),
        ),
      );
}

class SettingsPage extends ConsumerStatefulWidget {
  const SettingsPage({super.key});

  @override
  ConsumerState<SettingsPage> createState() => _SettingsPageState();
}

class _SettingsPageState extends ConsumerState<SettingsPage> {
  late final TextEditingController baseUrl;
  late final TextEditingController apiKey;
  @override
  void initState() {
    super.initState();
    final box = ref.read(settingsBoxProvider);
    baseUrl = TextEditingController(text: box.get('baseUrl', defaultValue: 'http://10.0.2.2:8000'));
    apiKey = TextEditingController(text: box.get('apiKey', defaultValue: ''));
  }
  @override
  void dispose() { baseUrl.dispose(); apiKey.dispose(); super.dispose(); }

  @override
  Widget build(BuildContext context) => ListView(padding: const EdgeInsets.all(16), children: [
        TextField(controller: baseUrl, decoration: const InputDecoration(labelText: 'API Base URL')),
        TextField(controller: apiKey, obscureText: true, decoration: const InputDecoration(labelText: 'API Key')),
        const SizedBox(height: 12),
        DropdownButtonFormField<String>(
          value: ref.watch(settingsBoxProvider).get('locale', defaultValue: 'ar'),
          decoration: const InputDecoration(labelText: 'Language'),
          items: const [
            DropdownMenuItem(value: 'ar', child: Text('العربية')),
            DropdownMenuItem(value: 'en', child: Text('English')),
          ],
          onChanged: (value) async {
            await ref.read(settingsBoxProvider).put('locale', value ?? 'ar');
            if (mounted) setState(() {});
          },
        ),
        const SizedBox(height: 16),
        FilledButton(
          onPressed: () async {
            await ref.read(settingsBoxProvider).put('baseUrl', baseUrl.text.trim());
            await ref.read(settingsBoxProvider).put('apiKey', apiKey.text.trim());
            ref.invalidate(apiProvider);
            if (mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Settings saved')));
          },
          child: const Text('Save settings'),
        ),
      ]);
}

class LoginPage extends ConsumerStatefulWidget {
  const LoginPage({super.key});

  @override
  ConsumerState<LoginPage> createState() => _LoginPageState();
}

class _LoginPageState extends ConsumerState<LoginPage> {
  late final TextEditingController baseUrl;
  late final TextEditingController apiKey;
  bool loading = false;

  @override
  void initState() {
    super.initState();
    final box = ref.read(settingsBoxProvider);
    baseUrl = TextEditingController(text: box.get('baseUrl', defaultValue: 'http://10.0.2.2:8000'));
    apiKey = TextEditingController(text: box.get('apiKey', defaultValue: ''));
  }

  @override
  void dispose() {
    baseUrl.dispose();
    apiKey.dispose();
    super.dispose();
  }

  Future<void> _signIn() async {
    setState(() => loading = true);
    try {
      final client = Dio(BaseOptions(baseUrl: baseUrl.text.trim()));
      String token = '';
      if (apiKey.text.trim().isNotEmpty) {
        final response = await client.post('/v1/auth/token',
            options: Options(headers: {'Authorization': 'Bearer ${apiKey.text.trim()}'}));
        token = response.data['access_token'] as String;
      } else {
        await client.get('/health');
      }
      final box = ref.read(settingsBoxProvider);
      await box.put('baseUrl', baseUrl.text.trim());
      await box.put('apiKey', apiKey.text.trim());
      await box.put('token', token);
      ref.invalidate(apiProvider);
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(
          content: Text(token.isEmpty ? 'Connected in open local-development mode' : 'Signed in successfully'),
        ));
      }
    } on DioException catch (error) {
      if (mounted) _showError(context, error);
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  @override
  Widget build(BuildContext context) => ListView(
        padding: const EdgeInsets.all(24),
        children: [
          const Icon(Icons.video_camera_front, size: 72),
          const SizedBox(height: 16),
          const Text('Connect to your Video Studio API', textAlign: TextAlign.center),
          TextField(controller: baseUrl, decoration: const InputDecoration(labelText: 'API Base URL')),
          TextField(controller: apiKey, obscureText: true,
              decoration: const InputDecoration(labelText: 'API Key (leave blank for local dev)')),
          const SizedBox(height: 16),
          FilledButton(
            onPressed: loading ? null : _signIn,
            child: Text(loading ? 'Connecting…' : 'Sign in'),
          ),
        ],
      );
}

class _ErrorPanel extends StatelessWidget {
  const _ErrorPanel({required this.message});
  final String message;
  @override
  Widget build(BuildContext context) => Center(child: Padding(
        padding: const EdgeInsets.all(24),
        child: Text(message, textAlign: TextAlign.center),
      ));
}

void _showError(BuildContext context, DioException error) {
  final detail = error.response?.data;
  final message = detail is Map ? detail['detail']?.toString() ?? error.message : error.message;
  ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message ?? 'Request failed')));
}
