package org.telegram.ui.Components.blur3.drawable;

import android.graphics.Canvas;

import androidx.annotation.NonNull;

import org.telegram.ui.Components.blur3.source.BlurredBackgroundSource;
import org.telegram.ui.Components.blur3.source.BlurredBackgroundSourceWrapped;

public class BlurredBackgroundDrawableSource extends BlurredBackgroundDrawable {
    private final BlurredBackgroundSource source;

    public BlurredBackgroundDrawableSource(BlurredBackgroundSource source) {
        super(source);
        this.source = source;
    }

    public void drawSource(android.graphics.Canvas canvas, BlurredBackgroundSource source) {
        superSourceDraw(canvas, source);
    }

    private void superSourceDraw(android.graphics.Canvas canvas, BlurredBackgroundSource source) {
        if (source != null) {
            source.draw(canvas, 0, 0, getBounds().width(), getBounds().height());
        }
    }

    @Override
    public void draw(@NonNull Canvas canvas) {
        drawSource(canvas, source);
    }

    @Override
    public BlurredBackgroundSource getSource() {
        return source;
    }
}
