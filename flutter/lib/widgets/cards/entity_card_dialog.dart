import 'package:flutter/material.dart';

import 'card_detail_sheet.dart';

/// Shows the card of one entity in a [CardDetailSheet] once [load] finished,
/// or the error with a Close button.
///
/// [watch] runs on every build (it may watch providers); [load] runs again
/// with its value whenever that changes. [onDispose] runs when the sheet is
/// gone (to close the service [load] uses).
Future<void> showEntityCardDialog<T>(
  BuildContext context, {
  required String noun,
  required Future<T> Function(Object? watched) load,
  required Widget Function(T entity) builder,
  Object? Function(BuildContext context)? watch,
  VoidCallback? onDispose,
  CardDetailIdentity? identity,
}) {
  return CardDetailSheet.show<void>(
    context,
    identity: identity,
    builder: (context) => _EntityCardSheet<T>(
      noun: noun,
      load: load,
      builder: builder,
      watch: watch,
      onDispose: onDispose,
    ),
  );
}

class _EntityCardSheet<T> extends StatefulWidget {
  const _EntityCardSheet({
    required this.noun,
    required this.load,
    required this.builder,
    this.watch,
    this.onDispose,
  });

  final String noun;
  final Future<T> Function(Object? watched) load;
  final Widget Function(T entity) builder;
  final Object? Function(BuildContext context)? watch;
  final VoidCallback? onDispose;

  @override
  State<_EntityCardSheet<T>> createState() => _EntityCardSheetState<T>();
}

class _EntityCardSheetState<T> extends State<_EntityCardSheet<T>> {
  Future<T>? _future;
  Object? _loadedFor;

  @override
  void dispose() {
    widget.onDispose?.call();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final watched = widget.watch?.call(context);
    if (_future == null || watched != _loadedFor) {
      _loadedFor = watched;
      _future = widget.load(watched);
    }

    return FutureBuilder<T>(
      future: _future,
      builder: (context, snapshot) {
        if (snapshot.connectionState != ConnectionState.done) {
          return const SizedBox.shrink();
        }

        if (snapshot.hasError || !snapshot.hasData) {
          return Card(
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    snapshot.error?.toString() ??
                        'Could not load ${widget.noun}.',
                    textAlign: TextAlign.center,
                    style: Theme.of(context).textTheme.bodyMedium,
                  ),
                  const SizedBox(height: 12),
                  FilledButton(
                    onPressed: () => Navigator.of(context).pop(),
                    child: const Text('Close'),
                  ),
                ],
              ),
            ),
          );
        }

        return CardDetailSheetContent(
          child: widget.builder(snapshot.data as T),
        );
      },
    );
  }
}
