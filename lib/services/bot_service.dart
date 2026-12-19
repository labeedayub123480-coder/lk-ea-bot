import 'dart:convert';
import 'package:firebase_auth/firebase_auth.dart';
import 'package:http/http.dart' as http;
import '../config.dart';
import '../models/bot_state.dart';

/// Talks to the cloud bridge (your backend + MetaApi) which actually
/// runs the robot 24/7 on the server. The phone only sends commands.
///
/// SECURITY: the broker password is sent ONCE to the bridge over HTTPS
/// to connect the account. It is never written to Firestore and never
/// stored on the phone.
class BotService {
  Future<String> _token() async {
    final t = await FirebaseAuth.instance.currentUser?.getIdToken();
    if (t == null) throw Exception('Not signed in');
    return t;
  }

  Map<String, String> _headers(String token) => {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer $token',
      };

  /// Connect (or reconnect) the member's broker account on the server.
  Future<void> connectBroker({
    required String brokerServer,
    required String login,
    required String password,
    required String platform, // 'mt5' | 'mt4'
  }) async {
    final token = await _token();
    final res = await http.post(
      Uri.parse('${AppConfig.apiBaseUrl}/bridge/connect'),
      headers: _headers(token),
      body: jsonEncode({
        'server': brokerServer,
        'login': login,
        'password': password,
        'platform': platform,
      }),
    );
    if (res.statusCode >= 400) {
      throw Exception(_err(res.body));
    }
  }

  /// Start the robot for this member with the chosen mode + risk.
  Future<void> start(BotState s) async {
    final token = await _token();
    final res = await http.post(
      Uri.parse('${AppConfig.apiBaseUrl}/bridge/start'),
      headers: _headers(token),
      body: jsonEncode(s.toSettings()),
    );
    if (res.statusCode >= 400) throw Exception(_err(res.body));
  }

  Future<void> stop() async {
    final token = await _token();
    final res = await http.post(
      Uri.parse('${AppConfig.apiBaseUrl}/bridge/stop'),
      headers: _headers(token),
    );
    if (res.statusCode >= 400) throw Exception(_err(res.body));
  }

  /// Emergency: close all trades and turn the bot off.
  Future<void> emergencyStop() async {
    final token = await _token();
    final res = await http.post(
      Uri.parse('${AppConfig.apiBaseUrl}/bridge/panic'),
      headers: _headers(token),
    );
    if (res.statusCode >= 400) throw Exception(_err(res.body));
  }

  /// AI chart scanner — upload a chart screenshot, get Buy/Sell + levels.
  Future<Map<String, dynamic>> scanChart(List<int> imageBytes) async {
    final token = await _token();
    final res = await http.post(
      Uri.parse('${AppConfig.apiBaseUrl}/ai/scan'),
      headers: _headers(token),
      body: jsonEncode({'image': base64Encode(imageBytes)}),
    );
    if (res.statusCode >= 400) throw Exception(_err(res.body));
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<void> removeAccount(String accountId) async {
    final token = await _token();
    final res = await http.post(
      Uri.parse('${AppConfig.apiBaseUrl}/bridge/remove'),
      headers: _headers(token),
      body: jsonEncode({'accountId': accountId}),
    );
    if (res.statusCode >= 400) throw Exception(_err(res.body));
  }

  Future<Map<String, dynamic>> supportChat(String message, [String lang = 'roman']) async {
    final token = await _token();
    final res = await http.post(
      Uri.parse('${AppConfig.apiBaseUrl}/support/chat'),
      headers: _headers(token),
      body: jsonEncode({'message': message, 'lang': lang}),
    );
    if (res.statusCode >= 400) throw Exception(_err(res.body));
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  String _err(String body) {
    try {
      final m = jsonDecode(body);
      return (m['error'] ?? m['message'] ?? body).toString();
    } catch (_) {
      return body.isEmpty ? 'Request failed' : body;
    }
  }
}
