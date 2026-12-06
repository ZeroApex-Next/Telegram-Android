package org.telegram.ui.Components.blur3.source;

import android.graphics.Canvas;

import org.telegram.ui.Components.blur3.drawable.BlurredBackgroundDrawable;
import org.telegram.utils.glass.source.GlassSource;

public interface BlurredBackgroundSource extends GlassSource {
    BlurredBackgroundDrawable createDrawable();

    void draw(Canvas canvas, float left, float top, float right, float bottom);


    default void dispatchOnDrawablesRelativePositionChange() {}

    /** [NagramX port] bridge for 13.4.4 glass sources (same draw contract). */
    static BlurredBackgroundSource of(@androidx.annotation.NonNull GlassSource glassSource) {
        return new BlurredBackgroundSource() {
            @Override
            public BlurredBackgroundDrawable createDrawable() {
                return new BlurredBackgroundDrawable(glassSource);
            }

            @Override
            public void draw(android.graphics.Canvas canvas, float left, float top, float right, float bottom) {
                glassSource.draw(canvas, left, top, right, bottom);
            }
        };
    }
}
