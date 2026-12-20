# Documento técnico

## 1. Contexto y restricciones

El sistema 'compartiendoapuntes' es una aplicación web colaborativa para intercambio de material académico en grupos públicos y privados, con autenticación social (Google y GitHub) y un esquema freemium con cuota de 1 GB y archivos de hasta 100 MB (excluyendo vídeo). El usuario ha fijado como restricciones obligatorias el uso de Node.js en backend, React en frontend, Microsoft SQL Server como base de datos relacional, Google Cloud (Google Cloud Storage para archivos y entorno de despliegue) y soporte múltiple de pasarelas de pago (Stripe, PayPal y tarjeta de crédito). El corpus documental cubre patrones para Node.js, Express, React, seguridad web, integración frontend-backend, migraciones/ORM, despliegue y webhooks, pero no dispone de fichas específicas para SQL Server ni para los SDKs de Stripe o PayPal.

## 2. Tecnologías seleccionadas

### Node.js

**Estado:** confirmada.

**Función:** Entorno de ejecución en servidor para la lógica de negocio, APIs y coordinación de servicios.

**Justificación:** Requisito confirmado por el usuario. Permite un modelo de entrada/salida asíncrono no bloqueante adecuado para coordinar servicios externos, APIs y persistencia.

### React

**Estado:** confirmada.

**Función:** Biblioteca de interfaz de usuario para la construcción de componentes interactivos en cliente.

**Justificación:** Requisito confirmado por el usuario. Facilita la gestión de estado de la interfaz, componentes reutilizables y paneles dinámicos para asignaturas y carpetas.

### SQL Server

**Estado:** confirmada.

**Función:** Sistema gestor de bases de datos relacional para el modelo de entidades, usuarios, grupos, metadatos y cuotas.

**Justificación:** Requisito confirmado por el usuario para la persistencia transaccional y relacional del producto.

### Google Cloud Storage / GCP

**Estado:** confirmada.

**Función:** Almacenamiento de objetos para archivos académicos (hasta 100 MB) y plataforma de infraestructura cloud.

**Justificación:** Requisito confirmado por el usuario para custodiar el contenido de los apuntes fuera de la base de datos relacional.

### Stripe y PayPal

**Estado:** confirmada.

**Función:** Pasarelas de procesamiento de pagos y gestión de suscripciones para el plan premium.

**Justificación:** Requisito confirmado por el usuario para dar soporte a pagos con tarjeta y múltiples alternativas de suscripción.

### Express

**Estado:** propuesta.

**Función:** Framework web HTTP para estructurar la API REST sobre Node.js mediante rutas y cadenas de middleware.

**Justificación:** Propuesta técnica basada en el corpus para desacoplar frontend y backend en Node.js, gestionando autenticación, autorización y validación.

### Webhooks HTTP

**Estado:** propuesta.

**Función:** Mecanismo de comunicación asíncrona para recibir eventos y confirmaciones de pago desde las pasarelas externas.

**Justificación:** Propuesta recomendada por el corpus para sincronizar cambios de estado de suscripción desde servicios externos aplicando validación de firmas e idempotencia.

### ORM / Driver de persistencia para SQL Server

**Estado:** pendiente.

**Función:** Capa de abstracción de datos, parametrización de consultas y gestión de migraciones versionadas.

**Justificación:** Pendiente de selección técnica: el corpus describe buenas prácticas de ORM y migraciones, pero no detalla herramientas específicas para SQL Server en Node.js (como Prisma, TypeORM o mssql).

## 3. Organización e integración de componentes

Se adopta una arquitectura desacoplada entre frontend (React) y backend (Node.js con Express), comunicados mediante una API REST orientada a contratos HTTP y formato JSON. La autenticación federada (Google y GitHub) se resolverá mediante estándares OpenID Connect/OAuth 2.0 en el backend, gestionando sesiones o tokens seguros con autorización verificada en cada recurso. Las subidas de archivos evitarán saturar el bucle de eventos de Node.js desacoplando la transferencia pesada hacia Google Cloud Storage (empleando por ejemplo URLs firmadas delegadas), mientras SQL Server registrará los metadatos, transacciones y control del límite de cuota (1 GB freemium). Las pasarelas Stripe y PayPal notificarán cobros y renovaciones a endpoints protegidos de tipo webhook, verificando firmas e implementando lógica idempotente.

## 4. Reglas de desarrollo

- Comprobar autenticación y autorización en el servidor para cada recurso y operación, sin delegar la seguridad en la interfaz.
- Validar y sanitizar en backend todas las entradas, rechazando tipos de archivo no permitidos (vídeo) y tamaños superiores a 100 MB.
- Separar reglas de negocio del transporte HTTP y de los objetos directos de solicitud (req) y respuesta (res) en Express.
- Almacenar contraseñas locales mediante funciones de hash específicas con salt por usuario y proteger sesiones según guías OWASP.
- Custodiar credenciales, claves de API y secretos fuera del código fuente mediante variables de entorno en el servidor, no enviándolos al navegador.
- Parametrizar todas las consultas a la base de datos para prevenir inyecciones SQL y gestionar transacciones explícitas para coherencia de datos.
- Implementar verificación de firma e idempotencia en los endpoints de webhooks que procesen confirmaciones de pago.
- Mostrar en la interfaz React estados claros de carga, error y ausencia de datos, manteniendo el renderizado sin efectos secundarios.
- Establecer una política de copias de seguridad periódicas, verificando planes de restauración con objetivos RPO y RTO definidos.
- Registrar eventos operativos y errores sin exponer información confidencial ni datos de pago en las trazas.

## 5. Fuentes y decisiones pendientes

- **02_backend/nodejs.md:** Fundamentación de Node.js como runtime de backend, control del bucle de eventos, gestión asíncrona y límites de procesamiento.
- **02_backend/express.md:** Propuesta y justificación de Express como framework web para rutas, middlewares de seguridad, validación y manejo centralizado de errores.
- **03_frontend/react.md:** Pautas de arquitectura de la interfaz con React, reglas de renderizado sin efectos secundarios y gestión de estado desacoplada.
- **06_apis_y_comunicacion/integracion_frontend_backend.md:** Diseño de contratos de API REST, políticas CORS, manejo de credenciales y sincronización de estados entre cliente y servidor.
- **08_seguridad/seguridad_web_autenticacion_y_autorizacion.md:** Definición de controles de autorización por recurso, hashing de credenciales, gestión de sesiones y federación con OAuth/OpenID Connect.
- **04_persistencia_y_modelado/acceso_a_datos_orm_y_migraciones.md:** Criterios para parametrización de consultas, gestión transaccional, evolución del esquema mediante migraciones y control del problema N+1.
- **06_apis_y_comunicacion/comunicacion_por_eventos_webhooks_y_websocket.md:** Especificación de recepción de eventos asíncronos mediante webhooks, validación de firmas de pasarelas e implementación de idempotencia.
- **09_calidad_y_operacion/despliegue_monitorizacion_y_copias_de_seguridad.md:** Criterios de despliegue, señales de observabilidad y políticas de copias de seguridad con objetivos RPO y RTO.
- **10_seleccion_e_integracion/combinaciones_tecnologicas_y_criterios_de_integracion.md:** Justificación del desacoplamiento de interfaz y backend API, definición de dependencias operativas y contratos claros.

**Decisiones pendientes**

- Selección del controlador y ORM o generador de consultas para Node.js compatible con SQL Server (por ejemplo, Prisma, TypeORM o mssql), dado que el corpus no detalla herramientas específicas para dicho motor.
- Definición exacta de los planes, precios y cuotas ampliadas del modelo premium (mencionado como pendiente en el PRD).
- Especificación y diseño de las herramientas de moderación y auditoría de contenidos para los administradores globales de la plataforma.
- Elección del servicio de ejecución y orquestación dentro de Google Cloud Platform (Google Cloud Run frente a Compute Engine o GKE) para desplegar los contenedores de frontend y backend.
- Definición de métricas de RPO y RTO junto con el procedimiento de copias de seguridad y restauración sobre la base de datos SQL Server.
