package tw.nekomimi.nekogram.utils;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.content.Context;
import android.os.Build;

import androidx.core.app.NotificationCompat;

import java.io.File;
import java.io.FileOutputStream;
import java.io.PrintWriter;
import java.io.StringWriter;

/**
 * [NagramX port] Installs an uncaught exception handler that survives a crash long enough to
 * write the stack to the app's external files dir and to show the first lines in a notification,
 * so a start-up crash can be diagnosed on a device without adb.
 */
public final class CrashLogger {

    private static final String CHANNEL = "nagramx-crash";
    private static Context appContext;
    private static Thread.UncaughtExceptionHandler previous;

    public static void install(Context context) {
        if (context == null) {
            return;
        }
        appContext = context.getApplicationContext();
        if (previous != null) {
            return;
        }
        previous = Thread.getDefaultUncaughtExceptionHandler();
        Thread.setDefaultUncaughtExceptionHandler((thread, throwable) -> {
            try {
                report(thread, throwable);
            } catch (Throwable ignore) {
            }
            if (previous != null) {
                previous.uncaughtException(thread, throwable);
            }
        });
    }

    private static void report(Thread thread, Throwable throwable) {
        final StringWriter sw = new StringWriter();
        sw.write("thread: " + thread.getName() + "\n");
        throwable.printStackTrace(new PrintWriter(sw));
        final String stack = sw.toString();

        // 1) file next to the app's external dir, easy to open with a file manager
        try {
            File dir = appContext.getExternalFilesDir(null);
            if (dir != null) {
                if (!dir.exists()) {
                    dir.mkdirs();
                }
                File out = new File(dir, "crash-" + System.currentTimeMillis() + ".txt");
                try (FileOutputStream fos = new FileOutputStream(out)) {
                    fos.write(stack.getBytes("UTF-8"));
                    fos.flush();
                }
            }
        } catch (Throwable ignore) {
        }

        // 2) notification with the exception type and the first frames
        try {
            NotificationManager nm = (NotificationManager) appContext.getSystemService(Context.NOTIFICATION_SERVICE);
            if (nm == null) {
                return;
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                NotificationChannel channel = new NotificationChannel(CHANNEL, "Crash", NotificationManager.IMPORTANCE_HIGH);
                nm.createNotificationChannel(channel);
            }
            StringBuilder body = new StringBuilder();
            for (String line : stack.split("\n")) {
                if (line.trim().isEmpty()) {
                    continue;
                }
                body.append(line.trim()).append('\n');
                if (body.length() > 400) {
                    break;
                }
            }
            Notification n = new NotificationCompat.Builder(appContext, CHANNEL)
                    .setSmallIcon(android.R.drawable.stat_notify_error)
                    .setContentTitle("NagramX crash: " + throwable.getClass().getSimpleName())
                    .setStyle(new NotificationCompat.BigTextStyle().bigText(body.toString()))
                    .setAutoCancel(true)
                    .build();
            nm.notify(1001, n);
        } catch (Throwable ignore) {
        }
    }


    private static final StringBuilder breadcrumbs = new StringBuilder();
    private static final int STAGE_NOTIFICATION_ID = 1002;

    /** Records how far the app got, as a notification and in the crash file. Survives a native crash. */
    public static void stage(String label) {
        if (appContext == null) {
            return;
        }
        final String line = System.currentTimeMillis() + "  " + label;
        synchronized (breadcrumbs) {
            breadcrumbs.append(line).append('\n');
            if (breadcrumbs.length() > 4000) {
                breadcrumbs.delete(0, breadcrumbs.length() - 4000);
            }
        }
        try {
            NotificationManager nm = (NotificationManager) appContext.getSystemService(Context.NOTIFICATION_SERVICE);
            if (nm == null) {
                return;
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                nm.createNotificationChannel(new NotificationChannel(CHANNEL, "Crash", NotificationManager.IMPORTANCE_HIGH));
            }
            String body;
            synchronized (breadcrumbs) {
                body = breadcrumbs.toString();
            }
            Notification n = new NotificationCompat.Builder(appContext, CHANNEL)
                    .setSmallIcon(android.R.drawable.stat_notify_error)
                    .setContentTitle("NagramX boot: " + label)
                    .setStyle(new NotificationCompat.BigTextStyle().bigText(body))
                    .setOnlyAlertOnce(true)
                    .setOngoing(true)
                    .build();
            nm.notify(STAGE_NOTIFICATION_ID, n);
        } catch (Throwable ignore) {
        }
    }

    private CrashLogger() {
    }
}
