//1-input
// fades the picture to black: u_x0 is how far, from 0 (fully shown) to 1 (black)
#ifdef GL_ES
precision mediump float;
#endif

varying vec2 v_texcoord;
uniform sampler2D u_tex0;
uniform float u_x0;

void main() {
    vec4 texColour = texture2D(u_tex0, v_texcoord);
    gl_FragColor = vec4(texColour.rgb * (1.0 - u_x0), texColour.a);
}
