"""Operación autocontenida para el intérprete de Blender. Recibe solo datos validados."""


def operar(p):
    import bpy
    import math

    ctx = bpy.context
    escena = ctx.scene
    escala = escena.unit_settings.scale_length if escena.unit_settings.system != 'NONE' else 1.0
    accion = p["accion"]
    activo = ctx.active_object
    objetos = escena.objects

    def datos(o):
        dim = " × ".join(f"{d * escala:.5g}" for d in o.dimensions)
        xyz = ", ".join(f"{v * escala:.5g}" for v in o.matrix_world.translation)
        materiales = ", ".join(s.name for s in o.material_slots if s.material)
        return (f"{o.name} ({o.type}) · {dim} m · posición ({xyz}) m"
                + (" · oculto" if not o.visible_get() else "")
                + (" · materiales " + materiales if materiales else ""))

    if accion == "escena":
        tipos = {}
        for item in objetos:
            tipos[item.type] = tipos.get(item.type, 0) + 1
        resumen = ", ".join(f"{n} {tipo}" for tipo, n in tipos.items())
        cabecera = f"{escena.name} · {len(objetos)} objetos. {resumen}. "
        cabecera += "Activo: " + (activo.name if activo else "ninguno")
        filas = [datos(o)[:240] for o in list(objetos)[:10]]
        if len(objetos) > 10:
            filas.append("Mostrando los primeros 10. Pide los detalles de un objeto por nombre.")
        return "\n".join([cabecera, *filas])

    if accion == "detalle":
        o = objetos.get(p["objeto"]) if p.get("objeto") else activo
        if not o:
            return "ERROR: Selecciona un objeto o indica su nombre exacto."
        return datos(o) + (f" · {len(o.data.vertices)} vértices, {len(o.data.polygons)} caras"
                           if o.type == "MESH" else "")

    if ctx.mode != "OBJECT":
        return "ERROR: Activa el modo Objeto en Blender."
    if accion in ("guardar", "exportar"):
        ruta = p["ruta"]
        fmt = p["formato"]
        sel = p.get("seleccion", False)
        if sel and not ctx.selected_objects:
            return "ERROR: No hay objetos seleccionados para exportar."
        if fmt == "blend":
            resultado = bpy.ops.wm.save_as_mainfile(filepath=ruta, copy=True, check_existing=False)
        elif fmt in ("glb", "gltf"):
            resultado = bpy.ops.export_scene.gltf(filepath=ruta, use_selection=sel,
                        export_format="GLB" if fmt == "glb" else "GLTF_SEPARATE")
        elif fmt == "fbx":
            resultado = bpy.ops.export_scene.fbx(filepath=ruta, use_selection=sel)
        elif fmt == "obj":
            resultado = bpy.ops.wm.obj_export(filepath=ruta, export_selected_objects=sel)
        elif fmt == "stl":
            resultado = bpy.ops.wm.stl_export(filepath=ruta, export_selected_objects=sel)
        elif fmt == "ply":
            resultado = bpy.ops.wm.ply_export(filepath=ruta, export_selected_objects=sel)
        elif fmt == "vrm":
            try:
                opciones = bpy.ops.export_scene.vrm.get_rna_type().properties
            except (AttributeError, RuntimeError, KeyError):
                return "ERROR: Instala y activa VRM Add-on for Blender para exportar VRM."
            rigs = [o for o in objetos if o.type == "ARMATURE" and (not sel or o.select_get())]
            if len(rigs) != 1:
                return "ERROR: VRM necesita un solo esqueleto humanoide configurado y sus mallas."
            args = {"filepath": ruta}
            if "armature_object_name" in opciones:
                args["armature_object_name"] = rigs[0].name
            if "export_only_selections" in opciones:
                args["export_only_selections"] = sel
            elif sel:
                return "ERROR: Esta versión del complemento VRM no permite limitar la selección."
            resultado = bpy.ops.export_scene.vrm(**args)
        else:
            return "ERROR: Formato desconocido."
        if "FINISHED" not in resultado:
            return "ERROR: El exportador no terminó. Revisa los avisos de Blender."
        return "Archivo generado."

    if accion == "crear":
        forma = p["forma"]
        lugar = tuple(x / escala for x in p["posicion"]) if "posicion" in p else escena.cursor.location.copy()
        lados = p.get("lados", 32)
        if forma in ("cuadrado", "rectangulo", "plano"):
            bpy.ops.mesh.primitive_plane_add(location=lugar)
        elif forma in ("cubo", "caja"):
            bpy.ops.mesh.primitive_cube_add(location=lugar)
        elif forma == "esfera":
            bpy.ops.mesh.primitive_uv_sphere_add(segments=lados, location=lugar)
        elif forma == "icoesfera":
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, location=lugar)
        elif forma in ("cilindro", "prisma"):
            bpy.ops.mesh.primitive_cylinder_add(vertices=lados, location=lugar)
        elif forma in ("cono", "piramide"):
            bpy.ops.mesh.primitive_cone_add(vertices=lados, location=lugar)
        elif "puntos" in p or forma == "estrella":
            if forma == "estrella":
                vertices = []
                for i in range(2*lados):
                    ang = math.pi/2 + math.pi*i/lados
                    radio = 1 if i%2 == 0 else .45
                    vertices.append((radio*math.cos(ang), radio*math.sin(ang), 0))
            else:
                vertices = [(x/escala, y/escala, 0) for x,y in p["puntos"]]
            mesh = bpy.data.meshes.new("Contorno")
            mesh.from_pydata(vertices, [], [list(range(len(vertices)))])
            mesh.update()
            bpy.ops.object.select_all(action="DESELECT")
            figura = bpy.data.objects.new("Contorno", mesh)
            ctx.collection.objects.link(figura)
            figura.location = lugar
            figura.select_set(True)
            ctx.view_layer.objects.active = figura
        elif forma in ("circulo", "poligono"):
            bpy.ops.mesh.primitive_circle_add(vertices=lados, fill_type='NGON', location=lugar)
        elif forma == "toro":
            bpy.ops.mesh.primitive_torus_add(major_segments=lados, location=lugar)
        elif forma == "mono":
            bpy.ops.mesh.primitive_monkey_add(location=lugar)
        elif forma == "texto":
            bpy.ops.object.text_add(location=lugar)
            ctx.object.data.body = p["texto"]
            ctx.object.data.extrude = p.get("extrusion", 0) / escala
        else:
            return "ERROR: Figura desconocida."
        o = ctx.object
        if p.get("nombre"):
            o.name = p["nombre"]
        if forma == "piramide" and lados == 4:
            # La base cuadrada debe tener sus aristas paralelas a X e Y.
            import mathutils
            o.data.transform(mathutils.Matrix.Rotation(math.pi / 4, 4, 'Z'))
    else:
        o = objetos.get(p["objeto"]) if p.get("objeto") else activo
        if not o or o.type not in ("MESH", "FONT") or o.library:
            return "ERROR: Indica una malla o texto editable por nombre exacto o selecciónalo."
        if accion == "duplicar":
            original = o
            o = original.copy()
            o.data = original.data.copy()
            ctx.collection.objects.link(o)
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            ctx.view_layer.objects.active = o
            if p.get("nombre"):
                o.name = p["nombre"]

    ctx.view_layer.update()
    if "medidas" in p:
        medidas = p["medidas"]
        if any(o.dimensions[i] < 1e-9 for i in range(len(medidas))):
            return "ERROR: No puedo dar tamaño a un eje plano. Usa dos medidas para una superficie."
        objetivo = list(o.dimensions)
        objetivo[:len(medidas)] = [valor / escala for valor in medidas]
        o.dimensions = objetivo
        ctx.view_layer.update()
    if "posicion" in p and accion != "crear":
        matriz = o.matrix_world.copy()
        matriz.translation = tuple(x / escala for x in p["posicion"])
        o.matrix_world = matriz
        ctx.view_layer.update()
    if "rotacion" in p:
        o.rotation_mode = "XYZ"
        o.rotation_euler = tuple(math.radians(x) for x in p["rotacion"])
    if "extrusion" in p and o.type == "MESH":
        grosor = o.modifiers.new(name="Grosor Sora", type="SOLIDIFY")
        grosor.thickness = p["extrusion"] / escala
        grosor.offset = 1
    if "bisel" in p:
        if o.type == "FONT":
            if o.data.users > 1:
                o.data = o.data.copy()
            o.data.bevel_depth = p["bisel"] / escala
        else:
            bisel = o.modifiers.new(name="Bisel Sora", type="BEVEL")
            bisel.width = p["bisel"] / (escala * max(.000001, max(abs(v) for v in o.scale)))
            bisel.segments = 4
    if "rgb" in p:
        if o.data.users > 1:
            o.data = o.data.copy()
        mat = bpy.data.materials.new("Sora " + p["color"])
        mat.use_nodes = True
        rgba = tuple(p["rgb"]) + (1.0,)
        mat.diffuse_color = rgba
        shader = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        shader.inputs["Base Color"].default_value = rgba
        o.data.materials.append(mat)
        if o.type == "MESH":
            for cara in o.data.polygons:
                cara.material_index = len(o.data.materials) - 1
        else:
            o.data.materials[0] = mat
    ctx.view_layer.update()
    return datos(o)
