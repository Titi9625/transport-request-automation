<?php
/**
 * Plugin Name: Transport Request Demo
 * Description: Local-only example form that forwards synthetic enquiries to n8n.
 * Version: 0.1.0
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

// When WordPress runs in a container, set this in wp-config.php to an address
// that the WordPress container can use to reach n8n. Never expose this demo publicly.
if ( ! defined( 'TRANSPORT_DEMO_WEBHOOK_URL' ) ) {
	define( 'TRANSPORT_DEMO_WEBHOOK_URL', 'http://127.0.0.1:5678/webhook/transport-request' );
}

function transport_demo_form() {
	$values = array(
		'pickup_postcode'   => '',
		'delivery_postcode' => '',
		'collection_date'   => '',
		'weight_kg'         => '',
	);
	$key = wp_generate_uuid4();
	$notice = '';
	$successful = false;
	$is_submission = isset( $_POST['transport_demo_submit'] );
	$page_url = get_permalink();
	$sample_url = add_query_arg( 'transport_demo_sample', '1', $page_url );

	if ( ! $is_submission && isset( $_GET['transport_demo_sample'] ) && '1' === $_GET['transport_demo_sample'] ) {
		$values = array(
			'pickup_postcode'   => '10115',
			'delivery_postcode' => '20095',
			'collection_date'   => current_datetime()->modify( '+1 day' )->format( 'Y-m-d' ),
			'weight_kg'         => '100',
		);
	}

	if ( $is_submission ) {
		$nonce = isset( $_POST['transport_demo_nonce'] ) ? sanitize_text_field( wp_unslash( $_POST['transport_demo_nonce'] ) ) : '';
		if ( ! wp_verify_nonce( $nonce, 'transport_demo_submit' ) ) {
			$notice = 'The form expired or the security check failed. Reload the page and try again.';
		} else {
			foreach ( $values as $name => $value ) {
				$values[ $name ] = isset( $_POST[ $name ] ) ? sanitize_text_field( wp_unslash( $_POST[ $name ] ) ) : '';
			}
			$key = isset( $_POST['submission_key'] ) ? sanitize_text_field( wp_unslash( $_POST['submission_key'] ) ) : '';
			$payload = $values;
			$payload['submission_key'] = $key;
			// Send a number when possible; invalid values remain visible to API validation.
			if ( is_numeric( $payload['weight_kg'] ) ) {
				$payload['weight_kg'] = (float) $payload['weight_kg'];
			}
			$response = wp_remote_post( TRANSPORT_DEMO_WEBHOOK_URL, array(
				'timeout' => 15,
				'headers' => array( 'Content-Type' => 'application/json' ),
				'body'    => wp_json_encode( $payload ),
			) );
			if ( is_wp_error( $response ) ) {
				$notice = 'Could not reach the workflow. The result is unknown; retry with the same information and submission key.';
			} else {
				$status = wp_remote_retrieve_response_code( $response );
				$data = json_decode( wp_remote_retrieve_body( $response ), true );
				if ( $status >= 200 && $status < 300 && is_array( $data ) && ! empty( $data['ok'] ) && isset( $data['request']['reference'], $data['request']['price_eur'] ) ) {
					$successful = true;
					$notice = sprintf( 'Request %1$s recorded. Demonstration quote: EUR %2$s. This is based on invented rules and is not a realistic transport price.', $data['request']['reference'], $data['request']['price_eur'] );
					if ( ! empty( $data['replayed'] ) ) {
						$notice .= ' This is the previously recorded request.';
					}
				} elseif ( is_array( $data ) && isset( $data['error']['message'] ) && is_string( $data['error']['message'] ) ) {
					$notice = $data['error']['message'];
					if ( isset( $data['error']['fields'] ) && is_array( $data['error']['fields'] ) ) {
						foreach ( $data['error']['fields'] as $field => $reason ) {
							if ( is_scalar( $reason ) ) {
								$notice .= ' ' . $field . ': ' . $reason . '.';
							}
						}
					}
					if ( 409 === $status ) {
						$notice .= ' Start a new request to use different information.';
					} elseif ( $status >= 500 ) {
						$notice .= ' The result may be unknown. Retry with the same information and submission key.';
					}
				} else {
					$notice = 'The workflow did not return a usable confirmation (HTTP ' . (int) $status . '). Retry with the same information and submission key.';
				}
			}
		}
	}

	ob_start();
	?>
	<div class="transport-demo">
		<p>Local demonstration only. Use invented data; the calculated price is not a real transport quote.</p>
		<?php if ( ! $is_submission ) : ?>
			<p><a href="<?php echo esc_url( $sample_url ); ?>">Load sample enquiry</a></p>
		<?php endif; ?>
		<?php if ( '' !== $notice ) : ?>
			<p role="<?php echo $successful ? 'status' : 'alert'; ?>"><strong><?php echo $successful ? 'Confirmed: ' : 'Not confirmed: '; ?></strong><?php echo esc_html( $notice ); ?></p>
		<?php endif; ?>
		<form method="post">
			<?php wp_nonce_field( 'transport_demo_submit', 'transport_demo_nonce' ); ?>
			<input type="hidden" name="submission_key" value="<?php echo esc_attr( $key ); ?>">
			<p><label>Collection postcode <input name="pickup_postcode" required value="<?php echo esc_attr( $values['pickup_postcode'] ); ?>"></label></p>
			<p><label>Delivery postcode <input name="delivery_postcode" required value="<?php echo esc_attr( $values['delivery_postcode'] ); ?>"></label></p>
			<p><label>Collection date <input name="collection_date" type="date" required value="<?php echo esc_attr( $values['collection_date'] ); ?>"></label></p>
			<p><label>Weight in kg <input name="weight_kg" type="number" min="0.01" max="25000" step="0.01" required value="<?php echo esc_attr( $values['weight_kg'] ); ?>"></label></p>
			<p><button type="submit" name="transport_demo_submit" value="1">Send request</button></p>
		</form>
		<p><a href="<?php echo esc_url( $page_url ); ?>">Start a new request</a>. If the result is unknown, retry unchanged using this form.</p>
	</div>
	<?php
	return ob_get_clean();
}
add_shortcode( 'transport_request_demo', 'transport_demo_form' );
