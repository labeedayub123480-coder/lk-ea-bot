import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../../theme.dart';
import '../../services/bot_service.dart';

const String kSupportWhatsApp = '923106000777';

/// AI support: checks the member's live robot status on the server and
/// answers in seconds. WhatsApp button for a human.
class SupportScreen extends StatefulWidget {
  const SupportScreen({super.key});
  @override
  State<SupportScreen> createState() => _SupportScreenState();
}

class _Msg {
  final String text;
  final bool me;
  final bool rtl;
  _Msg(this.text, this.me, this.rtl);
}

/// UI texts per language.
class _L {
  final String code, label, title, welcome, hint, wait, fail;
  final List<String> quick;
  final bool rtl;
  const _L(this.code, this.label, this.title, this.welcome, this.hint,
      this.wait, this.fail, this.quick, {this.rtl = false});
}

const _langs = <_L>[
  _L('roman', 'Roman Urdu', 'Support',
      'Assalam o Alaikum! Main LK EA BOT ka AI support hoon. Apna masla likhein — main aapka robot, broker aur account abhi check karke jawab deta hoon.',
      'Apna masla likhein…', 'Check kar raha hoon…',
      'Server se jawab nahi aaya. WhatsApp par rabta karein:',
      ['Robot trade nahi le raha', 'Error aa raha hai', 'Broker kaise link karun', 'Deposit kitna chahiye', 'Robot band kaise karun']),
  _L('en', 'English', 'Support',
      'Hello! I am the LK EA BOT AI support. Tell me your problem — I will check your robot, broker and account right now.',
      'Describe your problem…', 'Checking…',
      'No reply from the server. Contact us on WhatsApp:',
      ['Robot is not trading', 'I see an error', 'How to link my broker', 'Minimum deposit', 'How to stop the robot']),
  _L('ur', 'اردو', 'سپورٹ',
      'السلام علیکم! میں ایل کے ای اے بوٹ کا اے آئی سپورٹ ہوں۔ اپنا مسئلہ لکھیں — میں ابھی آپ کا روبوٹ، بروکر اور اکاؤنٹ چیک کر کے جواب دیتا ہوں۔',
      'اپنا مسئلہ لکھیں…', 'چیک کر رہا ہوں…',
      'سرور سے جواب نہیں آیا۔ واٹس ایپ پر رابطہ کریں:',
      ['روبوٹ ٹریڈ نہیں لے رہا', 'ایرر آ رہا ہے', 'بروکر کیسے لنک کروں', 'کتنا ڈپازٹ چاہیے', 'روبوٹ بند کیسے کروں'],
      rtl: true),
  _L('hi', 'हिन्दी', 'सपोर्ट',
      'नमस्ते! मैं LK EA BOT का AI सपोर्ट हूँ। अपनी समस्या लिखें — मैं अभी आपका रोबोट, ब्रोकर और अकाउंट चेक करके जवाब देता हूँ।',
      'अपनी समस्या लिखें…', 'चेक कर रहा हूँ…',
      'सर्वर से जवाब नहीं आया। WhatsApp पर संपर्क करें:',
      ['रोबोट ट्रेड नहीं ले रहा', 'एरर आ रहा है', 'ब्रोकर कैसे लिंक करूँ', 'कितना डिपॉज़िट चाहिए', 'रोबोट बंद कैसे करूँ']),
  _L('ar', 'العربية', 'الدعم',
      'مرحبًا! أنا الدعم الذكي لـ LK EA BOT. اكتب مشكلتك — سأفحص الروبوت والوسيط وحسابك الآن وأجيبك.',
      'اكتب مشكلتك…', 'جارٍ الفحص…',
      'لم يصل رد من الخادم. تواصل معنا على واتساب:',
      ['الروبوت لا يتداول', 'يظهر خطأ', 'كيف أربط الوسيط', 'الحد الأدنى للإيداع', 'كيف أوقف الروبوت'],
      rtl: true),
];

class _SupportScreenState extends State<SupportScreen> {
  final _bot = BotService();
  final _ctrl = TextEditingController();
  final _scroll = ScrollController();
  _L _lang = _langs.first;
  late List<_Msg> _msgs = [_Msg(_lang.welcome, false, _lang.rtl)];
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _loadLang();
  }

  Future<void> _loadLang() async {
    try {
      final p = await SharedPreferences.getInstance();
      final c = p.getString('support_lang');
      if (c != null) _setLang(_langs.firstWhere((l) => l.code == c, orElse: () => _langs.first), save: false);
    } catch (_) {}
  }

  void _setLang(_L l, {bool save = true}) {
    setState(() {
      _lang = l;
      _msgs = [_Msg(l.welcome, false, l.rtl)];
    });
    if (save) {
      SharedPreferences.getInstance().then((p) => p.setString('support_lang', l.code)).catchError((_) => true);
    }
  }

  Future<void> _send(String text) async {
    text = text.trim();
    if (text.isEmpty || _busy) return;
    setState(() {
      _msgs.add(_Msg(text, true, _lang.rtl));
      _busy = true;
      _ctrl.clear();
    });
    _toBottom();
    try {
      final r = await _bot.supportChat(text, _lang.code);
      _msgs.add(_Msg((r['reply'] ?? '').toString(), false, _lang.rtl));
    } catch (e) {
      _msgs.add(_Msg('${_lang.fail} +$kSupportWhatsApp', false, _lang.rtl));
    }
    if (mounted) setState(() => _busy = false);
    _toBottom();
  }

  void _toBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scroll.hasClients) {
        _scroll.animateTo(_scroll.position.maxScrollExtent,
            duration: const Duration(milliseconds: 250), curve: Curves.easeOut);
      }
    });
  }

  Future<void> _whatsapp() async {
    final uri = Uri.parse('https://wa.me/$kSupportWhatsApp?text=${Uri.encodeComponent('Assalam o Alaikum, LK EA BOT support chahiye')}');
    await launchUrl(uri, mode: LaunchMode.externalApplication);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(_lang.title),
        actions: [
          PopupMenuButton<_L>(
            tooltip: 'Language',
            onSelected: (l) => _setLang(l),
            itemBuilder: (_) => _langs
                .map((l) => PopupMenuItem(
                      value: l,
                      child: Row(children: [
                        Icon(l == _lang ? Icons.check : Icons.language,
                            size: 18, color: l == _lang ? AppColors.gold : AppColors.textMid),
                        const SizedBox(width: 10),
                        Text(l.label),
                      ]),
                    ))
                .toList(),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 14),
              child: Row(children: [
                const Icon(Icons.translate, color: AppColors.gold),
                const SizedBox(width: 6),
                Text(_lang.label, style: const TextStyle(color: AppColors.gold, fontWeight: FontWeight.w700)),
                const Icon(Icons.arrow_drop_down, color: AppColors.gold),
              ]),
            ),
          ),
        ],
      ),
      body: Column(children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 4),
          child: SizedBox(
            width: double.infinity,
            child: FilledButton.icon(
              style: FilledButton.styleFrom(
                  backgroundColor: const Color(0xFF25D366),
                  foregroundColor: Colors.white,
                  padding: const EdgeInsets.symmetric(vertical: 14)),
              onPressed: _whatsapp,
              icon: const Icon(Icons.chat),
              label: const Text('WhatsApp: +92 310 6000777',
                  style: TextStyle(fontWeight: FontWeight.w700)),
            ),
          ),
        ),
        Expanded(
          child: ListView.builder(
            controller: _scroll,
            padding: const EdgeInsets.all(16),
            itemCount: _msgs.length + (_busy ? 1 : 0),
            itemBuilder: (_, i) {
              if (i == _msgs.length) {
                return Align(
                  alignment: Alignment.centerLeft,
                  child: Padding(
                    padding: const EdgeInsets.all(8),
                    child: Text(_lang.wait, style: const TextStyle(color: AppColors.textMid)),
                  ),
                );
              }
              final m = _msgs[i];
              return Align(
                alignment: m.me ? Alignment.centerRight : Alignment.centerLeft,
                child: Container(
                  margin: const EdgeInsets.symmetric(vertical: 5),
                  padding: const EdgeInsets.all(12),
                  constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.8),
                  decoration: BoxDecoration(
                    color: m.me ? AppColors.gold.withOpacity(0.18) : AppColors.navyCard,
                    border: Border.all(color: m.me ? AppColors.gold : AppColors.border),
                    borderRadius: BorderRadius.circular(14),
                  ),
                  child: SelectableText(m.text,
                      textDirection: m.rtl ? TextDirection.rtl : TextDirection.ltr,
                      style: const TextStyle(height: 1.4)),
                ),
              );
            },
          ),
        ),
        SizedBox(
          height: 44,
          child: ListView(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.symmetric(horizontal: 12),
            children: _lang.quick
                .map((q) => Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 4),
                      child: ActionChip(label: Text(q), onPressed: () => _send(q)),
                    ))
                .toList(),
          ),
        ),
        SafeArea(
          top: false,
          child: Padding(
            padding: const EdgeInsets.fromLTRB(12, 6, 12, 10),
            child: Row(children: [
              Expanded(
                child: TextField(
                  controller: _ctrl,
                  minLines: 1,
                  maxLines: 4,
                  textInputAction: TextInputAction.send,
                  onSubmitted: _send,
                  textDirection: _lang.rtl ? TextDirection.rtl : TextDirection.ltr,
                  decoration: InputDecoration(hintText: _lang.hint),
                ),
              ),
              const SizedBox(width: 8),
              IconButton.filled(
                onPressed: _busy ? null : () => _send(_ctrl.text),
                icon: const Icon(Icons.send),
              ),
            ]),
          ),
        ),
      ]),
    );
  }
}
