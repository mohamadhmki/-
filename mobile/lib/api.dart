import 'package:dio/dio.dart';
import 'dart:typed_data';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:hive/hive.dart';

final settingsBoxProvider = Provider<Box<String>>((ref) => Hive.box<String>('settings'));

final apiProvider = Provider<StudioApi>((ref) {
  final box = ref.watch(settingsBoxProvider);
  return StudioApi(
    baseUrl: box.get('baseUrl', defaultValue: 'http://10.0.2.2:8000')!,
    apiKey: box.get('apiKey', defaultValue: '')!,
    token: box.get('token', defaultValue: '')!,
  );
});

class StudioApi {
  StudioApi({required String baseUrl, required this.apiKey, required this.token})
      : dio = Dio(BaseOptions(
          baseUrl: baseUrl.replaceFirst(RegExp(r'/$'), ''),
          connectTimeout: const Duration(seconds: 15),
          receiveTimeout: const Duration(seconds: 60),
          headers: {
            'Accept': 'application/json',
            if (apiKey.isNotEmpty) 'X-API-Key': apiKey,
            if (token.isNotEmpty) 'Authorization': 'Bearer $token',
          },
        ));

  final Dio dio;
  final String apiKey;
  final String token;

  Future<List<dynamic>> getProjects() async =>
      (await dio.get('/v1/projects')).data['items'] as List<dynamic>;

  Future<List<dynamic>> getLanguages() async =>
      (await dio.get('/v1/languages')).data['items'] as List<dynamic>;

  Future<List<dynamic>> getTemplates() async =>
      (await dio.get('/v1/templates')).data['items'] as List<dynamic>;

  Future<List<dynamic>> getVoices() async =>
      (await dio.get('/v1/voices')).data['items'] as List<dynamic>;

  Future<Map<String, dynamic>> createProject(String name) async =>
      Map<String, dynamic>.from((await dio.post('/v1/projects', data: {'name': name})).data);

  Future<Map<String, dynamic>> generate({
    required String prompt,
    required String kind,
    required String language,
    required String aspectRatio,
    required int duration,
    String? dialect,
    String? projectId,
    String? voiceId,
    String? templateId,
    bool avatarConsent = false,
  }) async =>
      Map<String, dynamic>.from((await dio.post('/v1/videos/generate', data: {
        'prompt': prompt,
        'kind': kind,
        'language': language,
        'dialect': dialect,
        'aspect_ratio': aspectRatio,
        'duration_seconds': duration,
        'project_id': projectId,
        'voice_id': voiceId,
        'template_id': templateId,
        'avatar_consent': avatarConsent,
      })).data);

  Future<Map<String, dynamic>> getJob(String id) async =>
      Map<String, dynamic>.from((await dio.get('/v1/jobs/$id')).data);

  Future<Map<String, dynamic>> chat(String message) async =>
      Map<String, dynamic>.from((await dio.post('/v1/chat', data: {
        'message': message,
        'locale': 'ar',
      })).data);

  Future<Uint8List> generateImage({
    required String prompt,
    required String aspectRatio,
  }) async {
    final response = await dio.post<List<int>>(
      '/v1/images/generate',
      data: {'prompt': prompt, 'aspect_ratio': aspectRatio},
      options: Options(responseType: ResponseType.bytes),
    );
    return Uint8List.fromList(response.data ?? const <int>[]);
  }

  String videoUrl(String id) => '${dio.options.baseUrl}/v1/videos/$id';
}
