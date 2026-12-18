import 'package:flutter/material.dart';
import '../../config.dart';
import '../../theme.dart';
import '../../services/auth_service.dart';
import '../../widgets/common.dart';
import 'signup_screen.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});
  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _email = TextEditingController();
  final _pass = TextEditingController();
  final _auth = AuthService();
  bool _loading = false;
  bool _obscure = true;

  Future<void> _submit() async {
    if (_email.text.isEmpty || _pass.text.isEmpty) {
      showError(context, 'Enter email and password');
      return;
    }
    setState(() => _loading = true);
    try {
      await _auth.signIn(_email.text, _pass.text);
    } catch (e) {
      if (mounted) showError(context, e);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const SizedBox(height: 40),
              ClipOval(child: Image.asset('assets/logo.png', width: 120, height: 120)),
              const SizedBox(height: 16),
              Text(AppConfig.appName,
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                      fontSize: 28,
                      fontWeight: FontWeight.w800,
                      letterSpacing: 1.5)),
              const SizedBox(height: 4),
              const Text(AppConfig.tagline,
                  textAlign: TextAlign.center,
                  style: TextStyle(color: AppColors.textMid)),
              const SizedBox(height: 40),
              TextField(
                controller: _email,
                keyboardType: TextInputType.emailAddress,
                decoration: const InputDecoration(labelText: 'Email'),
              ),
              const SizedBox(height: 14),
              TextField(
                controller: _pass,
                obscureText: _obscure,
                decoration: InputDecoration(
                  labelText: 'Password',
                  suffixIcon: IconButton(
                    icon: Icon(_obscure
                        ? Icons.visibility_off
                        : Icons.visibility),
                    onPressed: () => setState(() => _obscure = !_obscure),
                  ),
                ),
              ),
              Align(
                alignment: Alignment.centerRight,
                child: TextButton(
                  onPressed: () async {
                    if (_email.text.isEmpty) {
                      showError(context, 'Enter your email first');
                      return;
                    }
                    try {
                      await _auth.resetPassword(_email.text);
                      if (mounted) showOk(context, 'Reset email sent');
                    } catch (e) {
                      if (mounted) showError(context, e);
                    }
                  },
                  child: const Text('Forgot password?',
                      style: TextStyle(color: AppColors.cyan)),
                ),
              ),
              const SizedBox(height: 8),
              ElevatedButton(
                onPressed: _loading ? null : _submit,
                child: _loading
                    ? const SizedBox(
                        height: 20,
                        width: 20,
                        child: CircularProgressIndicator(
                            strokeWidth: 2, color: AppColors.navy))
                    : const Text('Log In'),
              ),
              const SizedBox(height: 16),
              TextButton(
                onPressed: () => Navigator.push(
                  context,
                  MaterialPageRoute(
                      builder: (_) => const SignupScreen()),
                ),
                child: const Text.rich(
                  TextSpan(
                    text: "No account?  ",
                    style: TextStyle(color: AppColors.textMid),
                    children: [
                      TextSpan(
                          text: 'Create one',
                          style: TextStyle(
                              color: AppColors.gold,
                              fontWeight: FontWeight.w700)),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
