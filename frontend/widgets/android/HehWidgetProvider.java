package __PACKAGE__.widgets;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.widget.RemoteViews;
import __PACKAGE__.R;

/** Static launcher shortcuts: no service, JS engine, microphone, network or stored user data. */
public abstract class HehWidgetProvider extends AppWidgetProvider {
    protected abstract int layout();

    private PendingIntent launch(Context context, String mode) {
        Intent intent = new Intent(Intent.ACTION_VIEW, Uri.parse("heh://search?mode=" + mode));
        intent.setClassName(context, "__ACTIVITY__");
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        // Direct activity PendingIntent avoids Android 12+ broadcast/service trampolines.
        return PendingIntent.getActivity(context, "voice".equals(mode) ? 1 : 2, intent,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    private void render(Context context, AppWidgetManager manager, int id) {
        RemoteViews views = new RemoteViews(context.getPackageName(), layout());
        views.setOnClickPendingIntent(R.id.heh_voice, launch(context, "voice"));
        views.setOnClickPendingIntent(R.id.heh_text, launch(context, "text"));
        manager.updateAppWidget(id, views);
    }

    @Override public void onUpdate(Context context, AppWidgetManager manager, int[] ids) {
        for (int id : ids) render(context, manager, id);
    }

    @Override public void onAppWidgetOptionsChanged(Context context, AppWidgetManager manager, int id, Bundle options) {
        render(context, manager, id);
    }

    @Override public void onReceive(Context context, Intent intent) {
        super.onReceive(context, intent);
        String action = intent.getAction();
        if (Intent.ACTION_MY_PACKAGE_REPLACED.equals(action) || Intent.ACTION_CONFIGURATION_CHANGED.equals(action)) {
            AppWidgetManager manager = AppWidgetManager.getInstance(context);
            onUpdate(context, manager, manager.getAppWidgetIds(new ComponentName(context, getClass())));
        }
    }
}
