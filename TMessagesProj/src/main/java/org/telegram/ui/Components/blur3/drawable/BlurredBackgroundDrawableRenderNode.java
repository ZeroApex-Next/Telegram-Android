package org.telegram.ui.Components.blur3.drawable;

import android.graphics.Rect;
import android.graphics.RectF;

import androidx.annotation.NonNull;

import org.telegram.ui.Components.blur3.source.BlurredBackgroundSource;
import org.telegram.utils.glass.source.GlassSource;

/**
 * [NagramX port] The fork rendered this through its own RenderNode implementation, reading the
 * package-private {@code boundProps} of {@link BlurredBackgroundDrawable}. 13.4.4 rewrote the
 * glass layer (GlassSource + BlurredBackgroundDrawable), so this is now a thin adapter that keeps
 * the small API the fork's blur source containers rely on:
 * {@code hasDisplayList()}, {@code getAlpha()}, {@code getPaddedBounds()},
 * {@code getPositionRelativeSource(RectF)} and {@code invalidateDisplayList()}.
 */
public class BlurredBackgroundDrawableRenderNode {

    private final BlurredBackgroundSource source;
    private final BlurredBackgroundDrawable delegate;

    public BlurredBackgroundDrawableRenderNode(@NonNull BlurredBackgroundSource source) {
        this.source = source;
        final GlassSource glassSource = new GlassSource() {
            @Override
            public void draw(@NonNull android.graphics.Canvas canvas, float left, float top, float right, float bottom) {
                source.draw(canvas, left, top, right, bottom);
            }
        };
        this.delegate = new BlurredBackgroundDrawable(glassSource);
    }

    public BlurredBackgroundDrawable getDrawable() {
        return delegate;
    }

    public BlurredBackgroundSource getSource() {
        return source;
    }

    /** The adapter has no display list of its own; the wrapped drawable always paints. */
    public boolean hasDisplayList() {
        final Rect bounds = delegate.getBounds();
        return !bounds.isEmpty();
    }

    public void invalidateDisplayList() {
        delegate.invalidateSelf();
    }

    public int getAlpha() {
        return delegate.getAlpha();
    }

    @NonNull
    public Rect getPaddedBounds() {
        return delegate.getPaddedBounds();
    }

    public void getPositionRelativeSource(@NonNull RectF out) {
        out.set(delegate.getPaddedBounds());
    }
}
