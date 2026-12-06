import 'dart:async';

import 'package:flutter/foundation.dart';

import '../models/tool_session.dart';

/// Syncs a timed-tool countdown notifier; returns true when the session expired.
///
/// Call [onExpired] once when remaining hits zero so HUDs can dismiss.
bool syncTimedSessionRemaining({
  required ToolSession? session,
  required ValueNotifier<Duration?> remainingListenable,
  required VoidCallback onExpired,
}) {
  final expires = session?.expiresAt;
  if (session == null || expires == null) {
    if (remainingListenable.value != null) {
      remainingListenable.value = null;
    }
    return false;
  }

  final left = expires.difference(DateTime.now().toUtc());
  if (left.isNegative || left == Duration.zero) {
    if (remainingListenable.value != Duration.zero) {
      remainingListenable.value = Duration.zero;
    }
    onExpired();
    return true;
  }

  final prev = remainingListenable.value;
  // Second precision so HUDs can dismiss the moment the clock hits zero.
  if (prev == null || prev.inSeconds != left.inSeconds) {
    remainingListenable.value = left;
  }
  return false;
}

/// The countdown of a timed tool session: [remainingListenable] for HUDs, ticking every
/// 250 ms while the session runs and stopping it locally when time is up.
mixin TimedSessionCountdown on ChangeNotifier {
  Timer? _countdownTimer;

  /// Countdown for HUD / tool cards — does not trigger [notifyListeners].
  final ValueNotifier<Duration?> remainingListenable = ValueNotifier<Duration?>(
    null,
  );

  Duration? get remaining => remainingListenable.value;

  /// The session being counted down.
  ToolSession? get countdownSession;

  bool get isActive;

  Future<void> stop({bool notifyServer = true});

  /// Called on each tick while the session is still active.
  @protected
  void onCountdownTick() {}

  @protected
  void startCountdown() {
    _countdownTimer?.cancel();
    _syncCountdown();
    _countdownTimer = Timer.periodic(const Duration(milliseconds: 250), (_) {
      if (_syncCountdown()) return;
      if (!isActive) {
        unawaited(stop(notifyServer: false));
        return;
      }
      onCountdownTick();
    });
  }

  @protected
  void stopCountdown() {
    _countdownTimer?.cancel();
    _countdownTimer = null;
  }

  /// Returns true when the session expired and local cleanup was started.
  bool _syncCountdown() {
    return syncTimedSessionRemaining(
      session: countdownSession,
      remainingListenable: remainingListenable,
      onExpired: () => unawaited(stop(notifyServer: false)),
    );
  }

  @override
  void dispose() {
    _countdownTimer?.cancel();
    remainingListenable.dispose();
    super.dispose();
  }
}
